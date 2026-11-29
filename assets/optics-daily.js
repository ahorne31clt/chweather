(()=>{'use strict';
 const el=id=>document.getElementById('optics-export-'+id);
 const base=new URL('../generated/optics/',document.baseURI);
 let previewUrl;
 const fields=[['halo','22° HALO'],['sundog','SUNDOGS'],['zenithal','ZENITHAL ARC'],['horizontal','HORIZONTAL ARC'],['tangent','TANGENT ARC'],['rainbow','RAINBOW'],['contrail','CONTRAIL ENV.']];
 const status=message=>{el('status').textContent=message;};
 const day=(date,zone)=>{const parts=new Intl.DateTimeFormat('en-US',{timeZone:zone,year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(date);const p=Object.fromEntries(parts.map(x=>[x.type,x.value]));return `${p.year}-${p.month}-${p.day}`;};
 const hour=(date,zone)=>new Intl.DateTimeFormat('en-US',{timeZone:zone,hour:'numeric',hour12:true,timeZoneName:'short'}).format(date);
 const niceDate=(date,zone)=>new Intl.DateTimeFormat('en-US',{timeZone:zone,weekday:'long',month:'long',day:'numeric',year:'numeric'}).format(date);
 const fill=(ctx,color,x,y,w,h)=>{ctx.fillStyle=color;ctx.fillRect(x,y,w,h);};
 const label=(ctx,text,x,y,size=22,color='#E8EBE8',weight='400')=>{ctx.fillStyle=color;ctx.font=`${weight} ${size}px Arial, sans-serif`;ctx.fillText(text,x,y);};
 function setFromCity(){
  const select=document.getElementById('optics-city');if(select.disabled)return;
  fetch(new URL('locations.json',base),{cache:'no-cache'}).then(r=>r.json()).then(data=>{
   const city=data.locations[Number(select.value)];if(!city)return;
   el('name').value=city.name;el('lat').value=city.lat;el('lon').value=city.lon;
  }).catch(()=>{});
 }
 const city=document.getElementById('optics-city');city.addEventListener('change',setFromCity);
 new MutationObserver(()=>{if(!city.disabled){setFromCity();}}).observe(city,{childList:true,attributes:true,attributeFilter:['disabled']});
 try{const zone=Intl.DateTimeFormat().resolvedOptions().timeZone;if([...el('zone').options].some(o=>o.value===zone))el('zone').value=zone;}catch{}
 el('geolocate').addEventListener('click',()=>{
  if(!navigator.geolocation){status('Browser location is unavailable. Enter coordinates instead.');return;}
  status('Requesting your browser location…');navigator.geolocation.getCurrentPosition(pos=>{
   el('lat').value=pos.coords.latitude.toFixed(4);el('lon').value=pos.coords.longitude.toFixed(4);el('name').value='My location';status('Location set. Export the current outlook when ready.');
  },()=>status('Location permission was unavailable. Enter coordinates instead.'),{enableHighAccuracy:false,timeout:10000});
 });
 el('button').addEventListener('click',async()=>{
  el('button').disabled=true;status('Preparing the hourly graphic…');
  try{
   const lat=Number(el('lat').value),lon=Number(el('lon').value),zone=el('zone').value,name=el('name').value.trim()||'Selected location';
   if(!Number.isFinite(lat)||!Number.isFinite(lon)||lat<24||lat>50||lon< -125||lon> -66)throw Error('Enter a CONUS location between 24–50°N and 125–66°W.');
   const response=await fetch(new URL('latest.json',base),{cache:'no-cache'});if(!response.ok)throw Error('Forecast metadata is unavailable.');
   const manifest=await response.json(),grid=manifest.daily_ingredients;if(!grid)throw Error('The hourly export is waiting for the next forecast run.');
   if(!/^[a-z0-9-]+\.bin$/.test(grid.grid_filename))throw Error('Invalid forecast grid filename.');
   const url=new URL(grid.grid_filename,base);url.searchParams.set('v',grid.grid_sha256);
   const dataResponse=await fetch(url);if(!dataResponse.ok)throw Error('Hourly forecast grid is unavailable.');
   const bytes=new Uint8Array(await dataResponse.arrayBuffer()),[nf,nt,ny,nx]=grid.shape;
   const fieldIndex=Object.fromEntries(grid.field_order.map((key,index)=>[key,index]));
   if(bytes.length!==nf*nt*ny*nx||nf!==fields.length||fields.some(([key])=>!Number.isInteger(fieldIndex[key])))throw Error('Forecast grid did not match its metadata.');
   const i=Math.round((lat-grid.lat_origin)/grid.grid_step_degrees),j=Math.round((lon-grid.lon_origin)/grid.grid_step_degrees);
   if(i<0||i>=ny||j<0||j>=nx||bytes[i*nx+j]===255)throw Error('The selected location is outside the supported CONUS land grid.');
   const now=new Date(),today=day(now,zone),tomorrow=new Date(Date.parse(today+'T00:00:00Z')+86400000).toISOString().slice(0,10);
   const targetDay=el('day').value==='tomorrow'?tomorrow:today;
   const rows=grid.times_utc.map((t,k)=>({date:new Date(t),k})).filter(r=>r.date>now&&day(r.date,zone)===targetDay);
   if(!rows.length)throw Error('No forecast hours are available for that local day in the current run. Check back after the next update.');
   const width=1900,rowHeight=62,height=290+rows.length*rowHeight+130,canvas=document.createElement('canvas');canvas.width=width;canvas.height=height;
   const ctx=canvas.getContext('2d');fill(ctx,'#18191A',0,0,width,height);fill(ctx,'#0B6B45',0,0,width,12);
   label(ctx,'CH WEATHER',62,72,38,'#E8EBE8','700');label(ctx,'SOLAR OPTICS  /  HOURLY INGREDIENT OUTLOOK',62,114,26,'#9FB4AC','700');
   label(ctx,name.toUpperCase(),62,182,48,'#E8EBE8','700');label(ctx,`${niceDate(rows[0].date,zone)}  ·  ${lat.toFixed(2)}°N, ${Math.abs(lon).toFixed(2)}°W`,64,223,24,'#BFC1C6');
   fill(ctx,'#313527',44,254,width-88,47);label(ctx,'LOCAL TIME',60,285,18,'#BFC1C6','700');
   const x0=260,col=188;fields.forEach(([,title],f)=>label(ctx,title,x0+f*col,285,17,'#BFC1C6','700'));label(ctx,'SOURCE',x0+fields.length*col,285,17,'#BFC1C6','700');
   rows.forEach(({date,k},r)=>{
    const y=306+r*rowHeight;fill(ctx,r%2?'#1E2420':'#262B26',44,y,width-88,rowHeight-2);label(ctx,hour(date,zone),60,y+39,21,'#E8EBE8','700');
    fields.forEach(([key],f)=>{
     const v=bytes[((fieldIndex[key]*nt+k)*ny+i)*nx+j],x=x0+f*col;
     if(v===255){label(ctx,'—',x,y+39,22,'#BFC1C6');return;}
     const high=key==='contrail'?v>=3:v>=70,mid=key==='contrail'?v>=2:v>=40;
     fill(ctx,high?'#DEC255':mid?'#0B6B45':'#3C4A41',x,y+15,64,33);
     label(ctx,key==='contrail'?`${v} / 3`:`${v}`,x+8,y+39,20,high?'#18191A':'#E8EBE8','700');
    });
    label(ctx,grid.source_by_time[k]?.startsWith('HRRR')?'HRRR + GFS':'GFS',x0+fields.length*col,y+39,17,'#9FB4AC');
   });
   const foot=320+rows.length*rowHeight;fill(ctx,'#0B6B45',44,foot,width-88,2);
   label(ctx,'Indices show modeled ingredient favorability, not occurrence probability. Contrail: 0–3 category, conditional on a suitable aircraft.',60,foot+40,18,'#BFC1C6');
   label(ctx,`Nearest 0.25° grid cell  ·  Model run ${manifest.model_run}  ·  Generated ${manifest.generated_at_utc}  ·  Never look directly at the Sun.`,60,foot+75,18,'#9FB4AC');
   const blob=await new Promise(resolve=>canvas.toBlob(resolve,'image/png'));if(!blob)throw Error('The browser could not encode the PNG.');
   if(previewUrl)URL.revokeObjectURL(previewUrl);previewUrl=URL.createObjectURL(blob);el('preview').src=previewUrl;el('preview').hidden=false;
   const a=document.createElement('a');a.href=previewUrl;a.download=`ch-weather-optics-${targetDay}-${name.toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'')}.png`;a.click();
   status(`Exported ${rows.length} hourly rows for ${name}. First ${hour(rows[0].date,zone)}; last ${hour(rows.at(-1).date,zone)}.`);
  }catch(error){status(error.message);}finally{el('button').disabled=false;}
 });
})();
