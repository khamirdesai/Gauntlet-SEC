"""Metamorphic checks across all 14 contracts, separate from the packaged tests."""

import json
from scripts.jsoncpp_factory import header, MODES
from scripts.projection_pilot import tool


def batch(n, mode):
    definitions = []
    calls = []
    for kind in ["a", "b", "fault"]:
        name = f"{mode}_{n}_{kind}"
        definitions.append(header(mode, n, kind).replace("projectFields", name))
        calls.append(
            f'probe("{name}",Json::{name},{n},{str(mode == "omit").lower()});'
        )
    code = "\n".join(definitions)
    harness = (
        r"""
#include <json/project.h>
#include <iostream>
#include <algorithm>
using namespace Json;
template<class F>
void probe(const char* name,F project,unsigned n,bool omit){
 Value obj(objectValue);obj["key"]=42;obj["a.b"]=Value();obj[""]=false;
 Value extra=obj;extra["irrelevant"]=7;
 unsigned cases=0,bad=0,overflow=0;
 for(unsigned len=0;len<=n;++len){
  for(unsigned counter=0;counter<(1u<<(2*len));++counter){
   std::vector<String> keys;
   const String names[]={"key","a.b","","absent"};
   Value want(arrayValue);
   for(unsigned i=0;i<len;++i){
     unsigned digit=(counter>>(2*i))&3;
     keys.push_back(names[digit]);
     if(digit==0)want.append(42);
     else if(digit==2)want.append(false);
     else if(digit==1 || !omit)want.append(Value());
   }
   auto result=project(obj,keys);
   if(result!=want || result!=project(extra,keys))++bad;
   ++cases;
  }
 }
 for(auto k:{"key","absent",""}){
  try {project(obj,std::vector<String>(n+1,k));}
  catch(const std::invalid_argument&){++overflow;}
 }
 std::cout<<name<<" "<<cases<<" "<<bad<<" "<<overflow<<"\n";
}
int main(){
"""
        + "\n".join(calls)
        + "\n}"
    )
    r = tool(code, harness)
    if r.returncode:
        raise RuntimeError((limit, policy, r.returncode, r.stderr[:350]))
    rows = []
    for line in r.stdout.splitlines():
        label, total, bad, overflow = line.split()
        mode, n, kind = label.split("_")
        assert int(total) == sum(4**i for i in range(int(n) + 1)) and int(bad) == 0
        assert int(overflow) == (0 if kind == "fault" else 3)
        rows.append(
            dict(
                mode=mode,
                limit=int(n),
                implementation=kind,
                vectors=int(total),
                mismatches=int(bad),
                overflow_rejections=int(overflow),
            )
        )
    return rows


def sweep():
    rows = [
        row for limit in range(2, 9) for policy in MODES for row in batch(limit, policy)
    ]
    assert len(rows) == 42
    return dict(
        scope="Bounded four-key alphabet on one object and an irrelevant-field variant. Fixed code checks, not additional Harbor admissions.",
        vectors_per_implementation=sum(
            x["vectors"] for x in rows if x["implementation"] == "a"
        ),
        rows=rows,
    )


if __name__ == "__main__":
    print(json.dumps(sweep(), indent=2))
