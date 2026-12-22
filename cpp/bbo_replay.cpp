// Offline Binance USD-M bookTicker quote replay; no FIFO or execution claims.
#include <algorithm>
#include <array>
#include <charconv>
#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <string_view>
#include <sys/resource.h>
#include <vector>
using U=uint64_t;
struct Quote { U id,t,bid,bq,ask,aq; };
U integer(std::string_view s) {
 U v=0; auto r=std::from_chars(s.data(),s.data()+s.size(),v);
 if(r.ec!=std::errc()||r.ptr!=s.data()+s.size())throw std::runtime_error("invalid integer");
 return v;
}
U decimal(std::string_view s) {
 auto pos=s.find('.'); auto before=s.substr(0,pos); U x=integer(before);
 if(x>std::numeric_limits<U>::max()/100000000ULL) throw std::runtime_error("decimal overflow");
 U out=x*100000000ULL;
 if(pos!=s.npos){auto after=s.substr(pos+1);if(after.empty()||after.size()>8)throw std::runtime_error("decimal precision");U a=integer(after);for(size_t i=after.size();i<8;++i)a*=10;if(a>std::numeric_limits<U>::max()-out)throw std::runtime_error("overflow");out+=a;}
 return out;
}
std::array<std::string_view,7> fields(const std::string& line) {
 std::array<std::string_view,7> f{};size_t start=0;
 for(size_t i=0;i<7;++i){size_t end=line.find(',',start);if(i==6){if(end!=std::string::npos)throw std::runtime_error("extra column");end=line.size();}else if(end==std::string::npos)throw std::runtime_error("short row");f[i]=std::string_view(line).substr(start,end-start);start=end+1;}
 return f;
}
int main(int argc,char**argv){try{
 if(argc!=4)throw std::runtime_error("usage: bbo_replay UTC_START_MS EXPECTED_ROWS_HINT SNAPSHOTS.csv < bookTicker.csv");
 U start=integer(argv[1]),hint=integer(argv[2]);if(hint>35000000)throw std::runtime_error("archive memory bound");
 std::ios::sync_with_stdio(false);std::cin.tie(nullptr);
 std::string line; if(!std::getline(std::cin,line))throw std::runtime_error("empty CSV");if(!line.empty()&&line.back()=='\r')line.pop_back();
 if(line!="update_id,best_bid_price,best_bid_qty,best_ask_price,best_ask_qty,transaction_time,event_time")throw std::runtime_error("schema mismatch");
 auto now=[](){return std::chrono::steady_clock::now();}; auto begin=now();
 std::vector<Quote> rows;rows.reserve(hint);U total=0,unordered=0,idback=0,outside=0,invalid=0,prevtime=0,previd=0;
 while(std::getline(std::cin,line)){
  if(!line.empty()&&line.back()=='\r')line.pop_back();
  auto f=fields(line);Quote q{integer(f[0]),integer(f[6]),decimal(f[1]),decimal(f[2]),decimal(f[3]),decimal(f[4])};U tx=integer(f[5]);++total;
  if(q.t<prevtime) ++unordered;
  if(q.id<previd) ++idback;
  prevtime=q.t;previd=q.id;
  if(q.t<start||q.t>=start+86400000ULL){++outside;continue;}
  if(!q.bid||q.ask<=q.bid||!q.bq||!q.aq||tx>q.t){++invalid;continue;}
  if(rows.size()>=35000000)throw std::runtime_error("archive row bound");
  rows.push_back(q);
 }
 auto parsed=now();std::sort(rows.begin(),rows.end(),[](const Quote&a,const Quote&b){return a.id<b.id||(a.id==b.id&&a.t<b.t);});
 U duplicates=0,conflicts=0; size_t w=0;
 for(size_t i=0;i<rows.size();){size_t j=i+1;bool conflict=false;
  while(j<rows.size()&&rows[j].id==rows[i].id){auto &a=rows[i],&b=rows[j];if(a.bid!=b.bid||a.ask!=b.ask||a.bq!=b.bq||a.aq!=b.aq)conflict=true;++j;}
  duplicates+=j-i-1;if(conflict){conflicts+=j-i;}else {rows[w++]=rows[i];}i=j;
 }
 rows.resize(w);
 std::sort(rows.begin(),rows.end(),[](const Quote&a,const Quote&b){return a.t<b.t||(a.t==b.t&&a.id<b.id);});
 auto ordered=now();
 std::ofstream out(argv[3]); if(!out)throw std::runtime_error("snapshot open failed");out<<"boundary_ms,quote_event_ms,update_id,bid_1e8,bid_qty_1e8,ask_1e8,ask_qty_1e8\n";
 size_t i=0;U snapshots=0,stale=0,staleid=0;Quote latest{};bool has=false;
 // Strict as-of: only quotes with event_time < observation boundary.
 // Reject delayed lower sequence updates even if event timestamp is later.
 for(U t=start+1000;t<=start+86400000ULL;t+=1000){
  while(i<rows.size()&&rows[i].t<t){if(!has||rows[i].id>latest.id){latest=rows[i];has=true;}else ++staleid;++i;}
  if(!has||t-latest.t>5000){++stale;continue;}
  out<<t<<','<<latest.t<<','<<latest.id<<','<<latest.bid<<','<<latest.bq<<','<<latest.ask<<','<<latest.aq<<'\n';++snapshots;
 }
 if(!out)throw std::runtime_error("snapshot write failed");
 auto end=now();rusage usage{}; getrusage(RUSAGE_SELF,&usage);
 auto sec=[](auto a,auto b){return std::chrono::duration<double>(b-a).count();};
 std::cout<<"{\"input_rows\":"<<total<<",\"unique_valid_quotes\":"<<rows.size()<<",\"archive_time_reversals\":"<<unordered<<",\"archive_id_reversals\":"<<idback<<",\"out_of_day\":"<<outside<<",\"invalid_quotes\":"<<invalid<<",\"duplicate_id_rows\":"<<duplicates<<",\"conflicting_id_rows\":"<<conflicts<<",\"stale_sequence_quotes\":"<<staleid<<",\"snapshots\":"<<snapshots<<",\"stale_or_missing_snapshots\":"<<stale<<",\"parse_s\":"<<sec(begin,parsed)<<",\"order_s\":"<<sec(parsed,ordered)<<",\"total_s\":"<<sec(begin,end)<<",\"rows_per_second\":"<<total/sec(begin,end)<<",\"peak_rss_kib\":"<<usage.ru_maxrss<<"}\n";
 return 0;
 }catch(const std::exception&e){std::cerr<<e.what()<<"\n";return 2;}}
