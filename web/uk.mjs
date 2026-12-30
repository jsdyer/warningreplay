import {$,el,link,select,get,svg,fmt,stamp} from "./shared.mjs";
import {archive,marks,filter,byMonth,differences,folderHint} from "./uk-model.mjs";
const libraryRoot="https://digital.nmla.metoffice.gov.uk/";
// The Met Office archive guide uses these three revisions as its example.
// Library record URLs are opaque. Match exact identifiers, never replay order.
const snowExample="cb7ef0b6-e44c-4abd-b868-e27d1fd5dd64";
const examplePages=new Map([
  ["NSWWS_"+snowExample+"_20250101_1112_Y_Sn","IO_a295c89d-e63d-4dfd-aa3d-28ff314befd0"],
  ["NSWWS_"+snowExample+"_20250102_1106_Y_SnIc","IO_e8b0a607-24a4-4907-9543-5ab4f2d06ee4"],
  ["NSWWS_"+snowExample+"_20250105_0351_Y_SnIc","IO_33d9c276-93f1-4df2-91cf-fb7af6548b34"]
]);
const startURL=new URL(location.href);
let timer,started=false;
const unique=list=>[...new Set(list)].sort();
const menu=(id,items,text)=>select("uk-"+id,[["",text],...items.map(x=>[x,x])],startURL.searchParams.get(id));
export function stopUK(){
  clearInterval(timer);timer=null;
  $("uk-play").textContent="Play";
}
export async function showUK(){
  if(started)return;
  started=true;
  activity().catch(()=>$("uk-api").textContent="The UK publication counts could not load. Try reloading.");
  try{
    const [library,map]=await Promise.all(["uk-archive","uk-map"].map(k=>get("./data/"+k+".json")));
    explorer(library,map);
    $("uk-ready").hidden=false;
    $("uk-loading").hidden=true;
  }catch(e){
    started=false;
    $("uk-loading").textContent="The UK archive could not open. Try again or follow the official library link below.";
  }
}
async function activity(){
  const data=await get("./data/uk.json");
  const days=Object.keys(data.days).sort().reverse();
  $("uk-api").textContent=fmt(data.count)+" publication changes observed since checks began "+stamp(data.first)+". Last checked "+stamp(data.checked)+"."+
    (data.gaps.length?" Some checks were over 24 hours apart.":"")+
    (!days.length?" No change events have been recorded yet. The historical replay above uses library records.":"");
  if(!days.length)return;
  $("uk-control").hidden=false;
  menu("day",days,"All recorded dates");
  menu("hazard",unique(days.flatMap(day=>Object.keys(data.days[day]))),"All weather");
  function draw(){
    const changes={},regions={};
    for(const day of days){
      if($("uk-day").value&&$("uk-day").value!==day)continue;
      for(const [name,stats] of Object.entries(data.days[day])){
        if($("uk-hazard").value&&$("uk-hazard").value!==name)continue;
        for(const [k,v] of Object.entries(stats.changes))changes[k]=(changes[k]||0)+v;
        for(const [k,v] of Object.entries(stats.regions))regions[k]=(regions[k]||0)+v;
      }
    }
    const total=(changes.ISSUED||0)+(changes.REVISED||0);
    $("uk-metrics").replaceChildren(el("p",total?(changes.REVISED||0)+" revisions among "+total+" new or revised entries.":"No matching issues or revisions."),
      el("p",["ISSUED","REVISED","CANCELLED","EXPIRED"].map(k=>k.toLowerCase()+" "+(changes[k]||0)).join(" · ")),
      el("p",Object.entries(regions).sort((a,b)=>b[1]-a[1]).map(([k,v])=>k+" "+v).join(" · ")));
  }
  $("uk-day").onchange=$("uk-hazard").onchange=draw;draw();
}
function explorer(lib,land){
  const all=archive(lib),families=new Map(),roots=Object.keys(lib.years);
  for(const item of all){
    if(!families.has(item.family))families.set(item.family,[]);
    families.get(item.family).push(item);
  }
  const fields=["q","level","type","place","from","to"];
  const field=k=>$("uk-"+k);
  const track=field("track"),step=field("step"),chart=field("bars"),map=field("map");
  let found=[],list=[],pos=0;
  menu("place",unique(all.flatMap(r=>r.regions)),"All regions");
  menu("type",unique(all.flatMap(r=>r.hazards)),"All weather");
  menu("level",unique(all.map(r=>r.level)),"All levels");
  field("q").value=new URLSearchParams(startURL.hash.slice(1)).get("query")||"";
  for(const k of ["from","to"])field(k).value=startURL.searchParams.get(k)||"";
  field("intro").textContent=fmt(all.length)+" archive entries from "+all[0].day+" to "+all.at(-1).day+". Search by place, weather or Met Office PDF filename.";
  const example=families.get(snowExample);
  if(example?.length>1){
    field("intro").append(" Try ",link("the January 2025 snow and ice example","?view=uk&record="+example[0].id+"&track=family"),".");
  }
  field("credit").textContent="Met Office Weather Warnings, British Crown "+roots[0]+"–"+Math.max(Number(roots.at(-1)),new Date().getUTCFullYear())+". Powered by Met Office data.";
  field("edition").textContent="Met Office Library metadata files for "+roots[0]+"–"+roots.at(-1)+" checked "+stamp(lib.checked)+". Checked weekly. The latest year may be incomplete.";
  const project=([lon,lat])=>[Math.round(21+(lon+10.7)*21),Math.round(12+(61-lat)*37.5)];
  for (const [code,rings] of Object.entries(land)){
    const d=rings.map(ring=>"M"+ring.map(project).join("L")+"Z").join("");
    map.append(svg("path",{d,fill:code==="GBR"?"#f4f8fa":"#8eb4c6",stroke:"#527792","stroke-width":0.8}));
  }
  const dots=svg("g",{});map.append(dots);
  function marker(name,xy,on,index){
    const [cx,cy]=project(xy);
    const g=svg("g",{class:"pin"});
    g.append(svg("title",{},name+" · filter"),svg("circle",{cx,cy,r:on?10:5,fill:on?"#153869":"#91abbc",stroke:"#fff","stroke-width":1.4}));
    if(on)g.append(svg("text",{x:cx,y:cy+4,"text-anchor":"middle",fill:"white","font-size":"12","font-weight":"bold"},index+1));
    g.onclick=()=>{field("place").value=name;search()};
    dots.append(g);
  }
  function url(r){
    const u=new URL(location.pathname,location.origin);
    u.searchParams.set("view","uk");
    if(r)u.searchParams.set("record",r.id);
    for(const k of fields.slice(1))if(field(k).value)u.searchParams.set(k,field(k).value);
    if(track.value)u.searchParams.set("track",track.value);
    if(field("q").value)u.hash=new URLSearchParams({query:field("q").value}).toString();
    field("link").href=u.href;
    if(!$("britain").hidden)history.replaceState(null,"",u);
  }
  function paint(){
    const r=list[pos];
    const family=families.get(r.family),version=family.indexOf(r);
    track.options[1].disabled=family.length<2;
    step.max=list.length-1;step.value=pos;
    field("tick").textContent=r.day+" · "+fmt(pos+1)+" of "+fmt(list.length)+" entries";
    field("back").disabled=pos===0;
    field("next").disabled=pos===list.length-1;
    field("play").disabled=step.disabled=list.length<2;
    field("stamp").textContent="Archive date · "+r.day;
    field("now").textContent=r.level+" · "+r.hazards.join(" and ");
    field("now").dataset.level=r.level;
    field("title").textContent=r.level+" · "+r.hazards.join(" and ");
    field("id").textContent=r.id;
    const named=r.regions.filter(t=>marks[t]);
    dots.replaceChildren();
    for(const [name,xy] of Object.entries(marks))marker(name,xy,named.includes(name),named.indexOf(name));
    field("places").textContent=r.regions.map(name=>marks[name]?(named.indexOf(name)+1)+". "+name:name).join(" · ");
    map.setAttribute("aria-label","Archive regions · "+r.regions.join(", "));
    const detail=field("details");
    detail.replaceChildren(el("strong",family.length===1?"One entry under this identifier":"Library version "+(version+1)+" of "+family.length));
    if(version)detail.append(el("p","Since the entry dated "+family[version-1].day),...differences(family[version-1],r).map(line=>el("div",line)));
    if(family.length>1){
      const button=el("button",track.value?"Return to matches":"Replay this warning");
      button.onclick=()=>{track.value=track.value?"":"family";switchTrack(true)};
      detail.append(button);
    }
    const first=family[0],day=folderHint(family);
    const page=examplePages.get(r.id);
    field("links").replaceChildren(
      page?link("View this version at the Met Office",libraryRoot+page+"/"):
        link("Open the "+first.year+" archive folder",libraryRoot+first.folder+"/"),
      " · ",link("Annual index",libraryRoot+r.source+"/"));
    field("folder").textContent="The Met Office files updates with the original warning."+
      (day?" Try the "+day+" folder, the earliest date in this replay for this identifier.":" Check the original issue date in the catalogue.");
    chart.querySelector('[aria-pressed="true"]')?.setAttribute("aria-pressed","false");
    chart.querySelector('[data-month="'+r.day.slice(0,7)+'"]')?.setAttribute("aria-pressed","true");
    url(r);
  }
  function jump(n){
    stopUK();
    pos=Math.max(0,Math.min(n,list.length-1));paint();
  }
  function calendar(){
    const counts=new Map(byMonth(found));
    const months=[...counts.keys()];
    const date=new Date(months[0]+"-01T00:00Z"),peak=Math.max(...counts.values());
    let month=months[0],i=0;
    chart.replaceChildren();
    while(month<=months.at(-1)){
      const v=counts.get(month)||0,row=el("button");
      row.title=month+" · "+v+" entries";
      row.setAttribute("aria-label",row.title);
      row.dataset.month=month;row.disabled=!v;
      row.style.setProperty("--height",Math.max(2,Math.round(v*100/peak))+"%");
      const first=i;
      row.onclick=()=>{track.value="";list=found;jump(first)};
      chart.append(row);
      date.setUTCMonth(date.getUTCMonth()+1);month=date.toISOString().slice(0,7);i+=v;
    }
    const best=months.find(k=>counts.get(k)===peak);
    field("axis").replaceChildren(el("span",months[0]),el("strong",best+" peak · "+peak),el("span",months.at(-1)));
  }
  function search(target){
    stopUK();track.value="";
    const params=Object.fromEntries(fields.map(k=>[k,field(k).value]));
    list=found=filter(all,params);
    field("stage").hidden=field("calendar").hidden=field("random").disabled=!found.length;
    field("change").disabled=!found.some(r=>families.get(r.family).length>1);
    field("count").textContent=found.length?fmt(found.length)+" matching entries · "+fmt(new Set(found.filter(r=>families.get(r.family).length>1).map(r=>r.family)).size)+" linked histories.":params.to&&params.from>params.to?"Set an end date on or after the start.":"No matches. Try another date, region or hazard.";
    if(!found.length){url(null);return}
    calendar();
    let index=found.findIndex(r=>r.id===target);
    if(index<0&&target&&startURL.searchParams.get("track")==="family"){
      const wanted=all.find(r=>r.id===target);
      if(wanted&&found.some(r=>r.family===wanted.family)){
        track.value="family";list=families.get(wanted.family);index=list.indexOf(wanted);
      }
    }
    jump(index<0?found.length-1:index);
  }
  function play(){
    if(timer){stopUK();return}
    if(pos===list.length-1)jump(0);
    field("play").textContent="Pause";
    timer=setInterval(()=>{if(pos<list.length-1){pos++;paint()}if(pos===list.length-1)stopUK()},1750);
  }
  function switchTrack(animate=false){
    const r=list[pos];
    list=track.value?families.get(r.family):found;
    const fallback=list.findIndex(item=>item.family===r.family);
    jump(animate&&track.value?0:list.includes(r)?list.indexOf(r):fallback);
    if(animate&&track.value)play();
  }
  field("play").onclick=play;
  field("back").onclick=()=>jump(pos-1);
  field("next").onclick=()=>jump(pos+1);
  step.oninput=()=>jump(+step.value);
  track.onchange=()=>switchTrack();
  field("reset").onclick=()=>{fields.forEach(k=>field(k).value="");search()};
  field("change").onclick=()=>{
    const options=found.filter(item=>families.get(item.family).length>1);
    const changes=options.filter(item=>{
      const versions=families.get(item.family),i=versions.indexOf(item);
      return i>0&&!differences(versions[i-1],item)[0].startsWith("Same ");
    });
    const pool=changes.length?changes:options;
    const chosen=pool[Math.floor(Math.random()*pool.length)];
    list=families.get(chosen.family);track.value="family";jump(Math.max(list.indexOf(chosen),1));
  };
  field("random").onclick=()=>{track.value="";list=found;jump(Math.floor(Math.random()*found.length))};
  for(const k of fields)field(k).oninput=()=>search();
  search(startURL.searchParams.get("record"));
  if(startURL.searchParams.get("track")==="family"&&list.length&&!track.value&&!track.options[1].disabled){
    track.value="family";switchTrack();
  }
}
