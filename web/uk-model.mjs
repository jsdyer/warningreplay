export const marks={
  "Orkney and Shetland":[-1.7,59.75],
  "Highlands and Eilean Siar":[-5,57.65],
  Grampian:[-2.55,57.3],
  "Central, Tayside and Fife":[-3.7,56.55],
  Strathclyde:[-5,55.9],
  "SW Scotland, Lothian Borders":[-3.25,55.25],
  "Northern Ireland":[-6.7,54.7],
  "Northwest England":[-2.8,54.1],
  "Northeast England":[-1.75,55.05],
  "Yorkshire and Humber":[-1,53.85],
  Wales:[-3.9,52.3],
  "West Midlands":[-2.1,52.5],
  "East Midlands":[-.7,52.9],
  "East of England":[.85,52.25],
  "South West England":[-3,50.9],
  "London and South East England":[-.2,51.2]
};
export function archive(library){
  const items=new Map();
  for(const [year,edition] of Object.entries(library.years)){
    for(const [id,level,hazards,regions] of edition.rows){
      const [,family,y,m,d,time]=id.match(/^NSWWS_(?:([0-9a-f-]{36})_)?(20\d\d)(\d\d)(\d\d)_(\d{4})/i);
      items.set(id,{id,family:family||id,day:y+'-'+m+'-'+d,time,level,hazards,regions,year,folder:edition.folder,source:edition.source});
    }
  }
  return [...items.values()].sort((a,b)=>(a.day+a.time+a.id).localeCompare(b.day+b.time+b.id));
}
export function filter(records,{q,place,type,level,from,to}){
  const words=q.toLowerCase().trim().split(/\s+/).map(word=>
    word.startsWith("nswws_")?word.replace(/\.pdf$/,""):word);
  return records.filter(r=>(!place||r.regions.includes(place))&&(!type||r.hazards.includes(type))&&
    (!level||r.level===level)&&(!from||r.day>=from)&&(!to||r.day<=to)&&
    words.every(w=>[r.day,r.id,r.level,...r.hazards,...r.regions].join(" ").toLowerCase().includes(w)));
}
// Updates can cross month and year boundaries. Use the full, sorted family,
// even if filters exclude the first indexed entry. The index can have gaps.
export function folderHint([first]){
  if(first.day.slice(0,4)!==first.year)return "";
  return first.day.replaceAll("-","");
}
export function byMonth(records){
  const counts=new Map();
  for (const r of records){
    const key=r.day.slice(0,7);
    counts.set(key,(counts.get(key)||0)+1);
  }
  return [...counts.entries()];
}
export function differences(before,after){
  const messages=[];
  for(const [name,k] of [["Weather","hazards"],["Regions","regions"]]){
    const plus=after[k].filter(x=>!before[k].includes(x)),minus=before[k].filter(x=>!after[k].includes(x));
    if (plus.length)messages.push(name+" added · "+plus.join(" · "));
    if (minus.length)messages.push(name+" removed · "+minus.join(" · "));
  }
  if(before.level!==after.level) messages.unshift(before.level+" → "+after.level);
  return messages.length?messages:["Same classification, weather types and regions. Times or details may have changed."];
}
