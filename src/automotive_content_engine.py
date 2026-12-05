"""Persistent Persian automotive content generator for Kermanji Auto Care.
Uses curated seeds first, then optional Gemini generation; never bypasses deduplication.
"""
from __future__ import annotations
import argparse, hashlib, json, os, re, time, urllib.request, urllib.error, unicodedata
from datetime import date, datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BANK=ROOT/"content/automotive_topics_fa.json"
ARCHIVE=ROOT/"content/automotive_content_archive.json"
OUT=ROOT/"output/automotive-content"
CATEGORIES=("روغن موتور","سوخت و فیلترها","سیالات خودرو","نگهداری عمومی")
WEIGHTS={"روغن موتور":50,"سوخت و فیلترها":20,"سیالات خودرو":15,"نگهداری عمومی":15}
def norm(s):
 s=unicodedata.normalize("NFKC",str(s or "")).replace("\u200c"," ")
 return re.sub(r"\s+"," ",re.sub(r"[^\w\s]"," ",s,flags=re.UNICODE)).strip().lower()
def fp(s): return hashlib.sha256(norm(s).encode()).hexdigest()
def read(p,default):
 try:return json.loads(p.read_text(encoding="utf-8"))
 except FileNotFoundError:return default
def archive_load():
 a=read(ARCHIVE,{"schema_version":1,"used":[]})
 if not isinstance(a,dict) or not isinstance(a.get("used"),list): raise RuntimeError("Archive malformed; refusing to overwrite.")
 return a
def candidate_text(x): return " ".join(str(x.get(k,"")) for k in ("title","hook","explain","symptom","action","caution","question","caption"))
def duplicate(s,used):
 n=norm(s); h=fp(s)
 for row in used:
  if row.get("fingerprint")==h:return True
  old=norm(row.get("source_text") or row.get("text",""))
  if old and SequenceMatcher(None,n,old).ratio()>=0.84:return True
 return False
def choose_category(used):
 counts={c:sum(1 for x in used if x.get("category")==c) for c in CATEGORIES}
 total=sum(counts.values())
 # choose the largest deficit against target mix; stable tie order
 return max(CATEGORIES,key=lambda c:(WEIGHTS[c]*(total+1)/100-counts[c],-CATEGORIES.index(c)))
def gemini_topic(category,seed):
 key=os.getenv("GEMINI_API_KEY","").strip()
 if not key:return None
 prompt=("به فارسی یک سناریوی آموزشی دقیق خودرو بساز. فقط JSON با کلیدهای title,hook,explain,symptom,action,caution,question برگردان. "
 "از توصیه مدل‌محور بدون منبع خودداری کن؛ در ابهام بگو دفترچه سازنده ملاک است. "
 f"دسته: {category}. موضوع الهام: {seed.get('title','آموزش نگهداری خودرو')}. "
 "متن تازه و غیرتکراری، کوتاه و مناسب ریلز باشد.")
 body=json.dumps({"contents":[{"parts":[{"text":prompt}]}],"generationConfig":{"temperature":0.85,"responseMimeType":"application/json"}}).encode()
 req=urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key="+key,data=body,headers={"Content-Type":"application/json"})
 for attempt in range(3):
  try:
   with urllib.request.urlopen(req,timeout=60) as r: data=json.loads(r.read())
   raw=data["candidates"][0]["content"]["parts"][0]["text"]
   x=json.loads(raw)
   required=("title","hook","explain","symptom","action","caution","question")
   if any(not str(x.get(k,"")).strip() for k in required):raise ValueError("incomplete generated JSON")
   return {"id":"ai-"+fp(json.dumps(x,ensure_ascii=False))[:16],"category":category,**x,"generated_by":"gemini-2.5-flash"}
  except Exception:
   if attempt==2:raise
   time.sleep(2**attempt)
def make_item(topic,day,seq):
 hook=topic.get("hook") or f"یک نکته مهم درباره {topic['title']} وجود دارد که در انتخاب و سرویس خودرو نباید نادیده بگیری."
 explain=topic.get("explain") or "مشخصات قطعه و سیال به طراحی خودرو و الزامات سازنده وابسته است."
 symptom=topic.get("symptom") or "انتخاب نامتناسب ممکن است باعث عملکرد نامطلوب یا هزینه تعمیر شود."
 action=topic.get("action") or "کد قطعه و مشخصات لازم را در دفترچه یا منبع رسمی سازنده بررسی کن."
 caution=topic.get("caution") or "برای نتیجه‌گیری درباره یک خودرو، مدل، سال و کد موتور باید مشخص باشد."
 question=topic.get("question") or "تا حالا این مورد را در سرویس خودرو بررسی کرده‌ای؟"
 beats=[hook,explain,symptom,action,caution,"جمع‌بندی: مشخصات و برنامه سرویس را با دفترچه سازنده خودروی خود تطبیق بده."]
 tags=["#KermanjiAutoCare","#AutoService_Kermanji","#نگهداری_خودرو"]
 if topic["category"]=="روغن موتور":tags += ["#روغن_موتور","#سرویس_خودرو"]
 elif topic["category"]=="سوخت و فیلترها":tags += ["#فیلتر_خودرو","#سیستم_سوخت"]
 else:tags += ["#آموزش_خودرو"]
 caption=topic["title"]+"\n\n"+explain+" "+action+"\n\nتوصیه مدل‌محور فقط با دفترچه و مشخصات دقیق خودرو معتبر است.\n\n"+" ".join(tags)
 story={"title":topic["title"],"frame_1":"سؤال امروز: "+question,"frame_2":"نکته: "+topic["action"],"frame_3":"برای توضیح کامل، ریلز امروز را ببین.","handle":"@AutoService_Kermanji"}
 return {"id":f"auto-{day.isoformat()}-{topic['id']}-{seq}","date":day.isoformat(),"brand":"Kermanji Auto Care","handle":"@AutoService_Kermanji","category":topic["category"],"topic_id":topic["id"],"title":topic["title"],"beats":beats,"caption":caption,"hashtags":tags,"story":story,"watermark":"@AutoService_Kermanji","logo_text":"Kermanji Auto Care","technical_review":"Model/year/engine-specific claims require OEM manual or official bulletin and a review date."}
def generate(day=None,count=1,commit=True):
 day=day or date.today()
 if not 1<=count<=3:raise ValueError("count must be 1..3")
 bank=read(BANK,{}); seeds=bank.get("seeds",[])
 if not seeds:raise RuntimeError("Topic seeds missing.")
 a=archive_load(); used=a["used"]; results=[]
 for seq in range(1,count+1):
  cat=choose_category(used+ [{"category":x["category"]} for x in results])
  options=[s for s in seeds if s["category"]==cat]
  selected=None
  for seed in options:
   x=dict(seed)
   if any(row.get("topic_id")==seed["id"] for row in used):continue
   if not duplicate(candidate_text(x),used):selected=x;break
  if selected is None:
   # Generate new topics on demand after seed exhaustion; API outage is a safe pause, never publish duplicates.
   selected=gemini_topic(cat, options[0] if options else {"title":"نگهداری ایمن خودرو"})
   if selected is None:raise RuntimeError(f"Seeds exhausted for {cat}; configure GEMINI_API_KEY to continue generation.")
   if duplicate(candidate_text(selected),used):raise RuntimeError("Generated topic failed semantic duplicate check; retry on next run.")
  item=make_item(selected,day,seq); results.append(item)
  combined="\n".join(item["beats"])+"\n"+item["caption"]
  used.append({"id":item["id"],"topic_id":selected["id"],"category":cat,"date":day.isoformat(),"fingerprint":fp(combined),"text":combined,"source_text":candidate_text(selected)})
 if commit:
  a.update(schema_version=1,used=used,updated_at=datetime.now(timezone.utc).isoformat())
  ARCHIVE.parent.mkdir(parents=True,exist_ok=True); ARCHIVE.write_text(json.dumps(a,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
  OUT.mkdir(parents=True,exist_ok=True);(OUT/f"daily_{day.isoformat()}.json").write_text(json.dumps({"brand":"Kermanji Auto Care","items":results},ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
 return results
def main():
 p=argparse.ArgumentParser();p.add_argument("--date",default=date.today().isoformat());p.add_argument("--count",type=int,default=1);p.add_argument("--dry-run",action="store_true");a=p.parse_args()
 for x in generate(date.fromisoformat(a.date),a.count,not a.dry_run):print(x["id"],"|",x["category"],"|",x["title"])
if __name__=="__main__":main()
