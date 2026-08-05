const $ = (s) => document.querySelector(s);
const esc = (v) => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let data;
let pointError='';
let pointTimer;
let hpTimer;
let rosterTimer;
let moveTimer;
let captureResult=null;
let captureProgress=null;
let unrecognizedOpponentSlots=new Set();
let savedParties=[];
let partyDraft=[];

function icon(p, cls='poke-icon') {
  return p.icon ? `<img class="${cls}" src="${esc(p.icon)}" alt="${esc(p.name)}" onerror="this.outerHTML='<span class=\'${cls} placeholder\'>?</span>'">` : `<span class="${cls} placeholder">?</span>`;
}
function types(p){return `<div class="types">${p.types.map(t=>`<span class="type ${t.key}">${esc(t.name)}</span>`).join('')}</div>`}
function moveName(p,key){return p.moveOptions.find(o=>o.key===key)?.name||key.replace(/^ja:/,'')}
function moveSlots(p){return [...(p.selectedMoves||[]),'','','',''].slice(0,4)}
const typeAssetNames={normal:'Normal',fighting:'Fight',flying:'Flying',poison:'Poison',ground:'Ground',rock:'Rock',bug:'Bug',ghost:'Ghost',steel:'Steel',fire:'Fire',water:'Water',grass:'Grass',electric:'Electric',psychic:'Psychic',ice:'Ice',dragon:'Dragon',dark:'Dark',fairy:'Fairy'};
const battleTypes=[['Normal','ノーマル'],['Fire','ほのお'],['Water','みず'],['Electric','でんき'],['Grass','くさ'],['Ice','こおり'],['Fighting','かくとう'],['Poison','どく'],['Ground','じめん'],['Flying','ひこう'],['Psychic','エスパー'],['Bug','むし'],['Rock','いわ'],['Ghost','ゴースト'],['Dragon','ドラゴン'],['Dark','あく'],['Steel','はがね'],['Fairy','フェアリー']];
function typeIcon(type,name){const asset=typeAssetNames[type];return asset?`<span class="move-type-badge" title="${esc(name)}タイプ"><img class="move-type-icon" src="https://raw.githubusercontent.com/ZeChrales/PogoAssets/master/static_assets/png/Badge_Type_${asset}_01.png" alt="${esc(name)}タイプ"></span>`:''}
function moveSelectors(p,side,index){const source=p.learnsetSource||{};if(!p.moveOptions.length)return `<div class="move-selectors empty-moves"><div class="move-select-title"><b>攻撃技</b><span>技データなし</span></div></div>`;return `<div class="move-selectors"><div class="move-select-title"><b>攻撃技</b><span>入力すると候補を絞り込みます（変化技は除外）</span></div>${moveSlots(p).map((selected,slot)=>{const option=p.moveOptions.find(o=>o.key===selected)||{};return `<label><small>技 ${slot+1}</small><span class="move-input-row">${typeIcon(option.type,option.typeName)}<span class="move-input-wrap"><input class="move-select suggest-input" data-side="${side}" data-index="${index}" data-slot="${slot}" value="${esc(moveName(p,selected))}" autocomplete="off" aria-autocomplete="list" aria-expanded="false" aria-label="${p.name}の技${slot+1}"><button type="button" class="move-toggle" aria-label="${p.name}の技${slot+1}候補をすべて表示">▼</button><div class="move-menu" hidden>${p.moveOptions.map(move=>`<button type="button" class="move-option" data-key="${esc(move.key)}" data-name="${esc(move.name)}">${esc(move.name)}</button>`).join('')}</div></span></span></label>`}).join('')}<small class="learnset-source">出典: ポケモン徹底攻略 / 取得日 ${esc(source.retrieved_at||'―')}</small></div>`}
function itemPicker(p,side,index){return `<div class="field item-field"><small>持ち物</small><div class="item-combobox"><input class="item-input suggest-input" data-side="${side}" data-index="${index}" value="${esc(p.item)}" autocomplete="off" aria-label="${p.name}の持ち物"><button type="button" class="item-toggle" data-side="${side}" data-index="${index}" aria-label="${p.name}の持ち物候補をすべて表示">▼</button><div class="item-menu" data-side="${side}" data-index="${index}" hidden>${p.itemOptions.map(item=>`<button type="button" class="item-option" data-key="${esc(item.key)}" data-name="${esc(item.name)}">${esc(item.name)}</button>`).join('')}</div></div></div>`}
function naturePicker(p,side,index){return `<div class="field"><small>性格</small><select class="nature-select" data-side="${side}" data-index="${index}" aria-label="${p.name}の性格">${p.natureOptions.map(n=>`<option value="${esc(n.key)}" ${n.key===p.natureKey?'selected':''}>${esc(n.name)}</option>`).join('')}</select></div>`}
function abilityPicker(p,side,index){return `<div class="field ability-field"><small>特性</small><select class="ability-select" data-side="${side}" data-index="${index}" aria-label="${p.name}の特性">${p.abilityOptions.map(a=>`<option value="${esc(a.key)}" ${a.key===p.abilityKey?'selected':''}>${esc(a.name_ja)}</option>`).join('')}</select></div>`}
function formControls(p,side,index){if(!p.formOptions?.length)return '';const stance=p.formOptions.some(form=>form.mode==='shield'||form.mode==='blade'),regional=p.formOptions.some(form=>['a','g','h'].includes(form.mode));const label=mode=>mode==='off'||mode==='base'?'通常':mode==='a'?'A':mode==='g'?'G':mode==='h'?'H':mode==='x'?'X':mode==='y'?'Y':mode==='shield'?'シールド':mode==='blade'?'ブレード':'メガ';return `<div class="mega-controls ${stance?'stance-controls':''}"><small>${stance?'フォルム':regional?'RF / メガ進化':'メガ進化'}</small><div>${p.formOptions.map(form=>`<button type="button" class="form-button ${p.form===form.key?'active':''}" data-side="${side}" data-index="${index}" data-form="${esc(form.key)}" title="${esc(form.name)}">${label(form.mode)}</button>`).join('')}</div></div>`}
function typeChangeControl(p,side,index){if(!p.typeChangeEnabled)return '';return `<div class="type-change-control"><label>変幻自在・現在タイプ<select class="type-change-select" data-side="${side}" data-index="${index}"><option value="">元のタイプ</option>${battleTypes.map(([key,name])=>`<option value="${key}" ${p.typeOverride===key?'selected':''}>${name}</option>`).join('')}</select></label><small>交代すると自動的に元へ戻ります</small></div>`}
function pokemonCard(p, side, index){
  const labels={hp:'HP',atk:'攻撃',def:'防御',spa:'特攻',spd:'特防',spe:'素早'};
  const currentHp=Math.floor(p.hp*p.hpPercent/100);
  return `<div class="card-head"><div><small>${side==='player'?'自分の場・攻撃側':'相手の場・防御側'}</small><h2>${esc(p.name)}</h2>${types(p)}</div><div class="identity">${icon(p)}<span class="level">レベル 50</span></div></div>
  <div class="info-grid">${abilityPicker(p,side,index)}${itemPicker(p,side,index)}${naturePicker(p,side,index)}<div class="field max-hp-field"><small>最大HP</small><b>${p.hp}</b></div></div>${formControls(p,side,index)}${typeChangeControl(p,side,index)}
  <div class="hp-row"><span>残存HP</span><input class="hp-slider ${p.hpPercent>=50?'hp-high':p.hpPercent>=20?'hp-mid':'hp-low'}" data-side="${side}" data-index="${index}" type="range" min="0" max="100" step="1" value="${p.hpPercent}" aria-label="${p.name}の残存HP"><span class="hp-readout"><b>${p.hpPercent}%</b><small>${currentHp} / ${p.hp}</small></span></div>
  <div class="stats-heading"><b>能力値</b><span class="${pointError?'point-error':p.statPointTotal>66?'point-over':''}">${pointError||`括弧内：能力ポイント　合計 ${p.statPointTotal} / 66`}</span></div>
  <div class="stats">${Object.entries(p.stats).map(([k,v])=>`<div class="stat ${p.natureUp===k?'nature-up':p.natureDown===k?'nature-down':''}"><small>${labels[k]}</small><b class="stat-value">${v.value}</b><div class="point-stepper"><button type="button" class="point-step" data-delta="-1" aria-label="${p.name} ${labels[k]}の能力ポイントを減らす">−</button><input class="stat-point-input" data-side="${side}" data-index="${index}" data-stat="${k}" type="number" min="0" max="32" step="1" value="${v.point}" aria-label="${p.name} ${labels[k]}の能力ポイント"><button type="button" class="point-step" data-delta="1" aria-label="${p.name} ${labels[k]}の能力ポイントを増やす">＋</button></div><div class="point-quick-row"><button type="button" class="point-quick" data-value="0" aria-label="${p.name} ${labels[k]}の能力ポイントを最小にする">最小</button><button type="button" class="point-quick" data-value="32" aria-label="${p.name} ${labels[k]}の能力ポイントを最大にする">最大</button></div>${k==='hp'?'':`<div class="stage-control"><small>能力ランク</small><div class="point-stepper"><button type="button" class="stage-step" data-delta="-1">−</button><input class="stat-stage-input" data-side="${side}" data-index="${index}" data-stat="${k}" type="number" min="-6" max="6" step="1" value="${v.stage||0}" aria-label="${p.name} ${labels[k]}の能力ランク"><button type="button" class="stage-step" data-delta="1">＋</button></div></div>`}</div>`).join('')}</div>${moveSelectors(p,side,index)}`;
}
function pointPayload(side){return data[side].map(p=>p.resetBuild?null:Object.fromEntries(Object.entries(p.stats).map(([k,v])=>[k,v.point])))}
function stagesPayload(side){return data[side].map(p=>Object.fromEntries(Object.entries(p.stats).filter(([k])=>k!=='hp').map(([k,v])=>[k,v.stage||0])))}
function hpPayload(side){return data[side].map(p=>p.hpPercent)}
function movesPayload(side){return data[side].map(p=>p.resetBuild?null:p.selectedMoves)}
function itemsPayload(side){return data[side].map(p=>p.resetBuild?null:p.itemKey)}
function formsPayload(side){return data[side].map(p=>p.form)}
function naturesPayload(side){return data[side].map(p=>p.resetBuild?null:p.natureKey)}
function abilitiesPayload(side){return data[side].map(p=>p.resetBuild?'':p.abilityKey)}
function rosterPayload(side){return data[side].map(p=>p.rosterKey)}
function typesPayload(side){return data[side].map(p=>p.typeOverride||null)}
async function recalculate(){
  const activePlayer=data.activePlayer,activeOpponent=data.activeOpponent;
  const battle=data.battle||{};
  const selectedMoveSlots={player:data.player.map(p=>p.resetBuild?null:[...(p.selectedMoves||[])]),opponent:data.opponent.map(p=>p.resetBuild?null:[...(p.selectedMoves||[])])};
  const response=await fetch('/api/calculate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({player:pointPayload('player'),opponent:pointPayload('opponent'),playerStatStages:stagesPayload('player'),opponentStatStages:stagesPayload('opponent'),playerHp:hpPayload('player'),opponentHp:hpPayload('opponent'),playerMoves:movesPayload('player'),opponentMoves:movesPayload('opponent'),playerItems:itemsPayload('player'),opponentItems:itemsPayload('opponent'),playerForms:formsPayload('player'),opponentForms:formsPayload('opponent'),playerNatures:naturesPayload('player'),opponentNatures:naturesPayload('opponent'),playerAbilities:abilitiesPayload('player'),opponentAbilities:abilitiesPayload('opponent'),playerRoster:rosterPayload('player'),opponentRoster:rosterPayload('opponent'),playerTypes:typesPayload('player'),opponentTypes:typesPayload('opponent'),weather:battle.weather||'none',field:battle.field||'none',playerReflect:!!battle.playerReflect,playerLightScreen:!!battle.playerLightScreen,opponentReflect:!!battle.opponentReflect,opponentLightScreen:!!battle.opponentLightScreen})});
  const next=await response.json();
  if(!response.ok)throw new Error(next.error||'再計算に失敗しました');
  data=next; data.activePlayer=activePlayer; data.activeOpponent=activeOpponent;
  for(const side of ['player','opponent'])selectedMoveSlots[side].forEach((slots,index)=>{if(slots)data[side][index].selectedMoves=[...slots]});
  render();
}
async function applyPointInput(input){
    const side=input.dataset.side,index=Number(input.dataset.index),stat=input.dataset.stat;
    const value=Number(input.value),pokemon=data[side][index];
    if(!Number.isInteger(value)||value<0||value>32){pointError='各能力ポイントは0～32で入力してください';render();return}
    pointError=''; pokemon.stats[stat].point=value;
    try{await recalculate()}catch(error){pointError=error.message;render()}
}
function bindPointInputs(){
  document.querySelectorAll('.stat-point-input').forEach(input=>{
    input.oninput=()=>{clearTimeout(pointTimer);pointTimer=setTimeout(()=>applyPointInput(input),180)};
    input.onchange=()=>{clearTimeout(pointTimer);applyPointInput(input)};
  });
  document.querySelectorAll('.point-step').forEach(button=>button.onclick=()=>{
    const input=button.parentElement.querySelector('.stat-point-input');
    const next=Math.max(0,Math.min(32,Number(input.value)+Number(button.dataset.delta)));
    if(next===Number(input.value))return;
    input.value=next;applyPointInput(input);
  });
  document.querySelectorAll('.point-quick').forEach(button=>button.onclick=()=>{
    const input=button.closest('.stat').querySelector('.stat-point-input');
    const next=Number(button.dataset.value);
    if(next===Number(input.value))return;
    input.value=next;applyPointInput(input);
  });
  const applyStage=async input=>{
    const value=Number(input.value);
    if(!Number.isInteger(value)||value < -6||value > 6){pointError='能力ランクは-6～+6で入力してください';render();return}
    pointError='';data[input.dataset.side][Number(input.dataset.index)].stats[input.dataset.stat].stage=value;
    try{await recalculate()}catch(error){pointError=error.message;render()}
  };
  document.querySelectorAll('.stat-stage-input').forEach(input=>{input.onchange=()=>applyStage(input)});
  document.querySelectorAll('.stage-step').forEach(button=>button.onclick=()=>{const input=button.parentElement.querySelector('.stat-stage-input');input.value=Math.max(-6,Math.min(6,Number(input.value)+Number(button.dataset.delta)));applyStage(input)});
}
function bindBattleInputs(){
  const setMoveMenu=(input,show,all=false)=>{const menu=input.parentElement.querySelector('.move-menu'),query=all?'':input.value.trim().toLocaleLowerCase('ja');let visible=0;menu.querySelectorAll('.move-option').forEach(option=>{const matched=!query||option.dataset.name.toLocaleLowerCase('ja').includes(query);option.hidden=!matched;if(matched)visible++});menu.hidden=!show||visible===0;input.setAttribute('aria-expanded',String(!menu.hidden));};
  document.querySelectorAll('.hp-slider').forEach(input=>input.oninput=()=>{
    const side=input.dataset.side,index=Number(input.dataset.index),value=Number(input.value);
    data[side][index].hpPercent=value;
    const readout=input.nextElementSibling;
    readout.querySelector('b').textContent=`${value}%`;
    readout.querySelector('small').textContent=`${Math.floor(data[side][index].hp*value/100)} / ${data[side][index].hp}`;
    input.style.setProperty('--hp-width',`${value}%`);
    clearTimeout(hpTimer);hpTimer=setTimeout(()=>recalculate().catch(error=>{pointError=error.message;render()}),180);
  });
  document.querySelectorAll('.move-select').forEach(input=>{const applyMove=()=>{
    const side=input.dataset.side,index=Number(input.dataset.index),slot=Number(input.dataset.slot),pokemon=data[side][index];
    const option=pokemon.moveOptions.find(o=>o.name===input.value||o.key===input.value);
    if(!option){pointError='候補にある攻撃技を選択してください';render();return}
    const selected=moveSlots(pokemon);selected[slot]=option.key;
    const chosen=selected.filter(Boolean);if(new Set(chosen).size!==chosen.length){pointError='同じ技を複数の技枠には設定できません';render();return}
    if(pokemon.selectedMoves[slot]===option.key)return;
    pointError='';data[side][index].selectedMoves=selected;
    recalculate().catch(error=>{pointError=error.message;render()});
  };input.oninput=()=>{clearTimeout(moveTimer);setMoveMenu(input,true,false)};input.onfocus=()=>{if(input.value.trim())setMoveMenu(input,true,false)};input.onkeydown=event=>{if(event.key==='Escape')setMoveMenu(input,false)};input.onchange=()=>{clearTimeout(moveTimer);const pokemon=data[input.dataset.side][Number(input.dataset.index)];if(pokemon.moveOptions.some(o=>o.name===input.value||o.key===input.value))applyMove()}});
  document.querySelectorAll('.move-toggle').forEach(button=>button.onclick=()=>{const input=button.parentElement.querySelector('.move-select'),wasOpen=input.getAttribute('aria-expanded')==='true';document.querySelectorAll('.move-menu').forEach(other=>other.hidden=true);document.querySelectorAll('.move-select').forEach(other=>other.setAttribute('aria-expanded','false'));input.focus();setMoveMenu(input,!wasOpen,true)});
  document.querySelectorAll('.move-option').forEach(option=>option.onmousedown=event=>{event.preventDefault();const menu=option.closest('.move-menu'),wrap=menu.parentElement,input=wrap.querySelector('.move-select'),side=input.dataset.side,index=Number(input.dataset.index),slot=Number(input.dataset.slot),pokemon=data[side][index],selected=moveSlots(pokemon);selected[slot]=option.dataset.key;const chosen=selected.filter(Boolean);if(new Set(chosen).size!==chosen.length){pointError='同じ技を複数の技枠には設定できません';render();return}input.value=option.dataset.name;pokemon.selectedMoves=selected;menu.hidden=true;input.setAttribute('aria-expanded','false');pointError='';recalculate().catch(error=>{pointError=error.message;render()})});
  document.querySelectorAll('.item-input').forEach(input=>{
   input.oninput=()=>{const menu=input.parentElement.querySelector('.item-menu'),query=input.value.trim();menu.hidden=false;menu.querySelectorAll('.item-option').forEach(option=>option.hidden=query&&!option.dataset.name.includes(query))};
   input.onchange=()=>{
    const side=input.dataset.side,index=Number(input.dataset.index),pokemon=data[side][index];
    const option=pokemon.itemOptions.find(o=>o.name===input.value||o.key===input.value);
    if(!option){pointError='候補にある持ち物を選択してください';render();return}
    pointError='';pokemon.itemKey=option.key;recalculate().catch(error=>{pointError=error.message;render()});
   };
  });
  document.querySelectorAll('.item-toggle').forEach(button=>button.onclick=()=>{const menu=button.parentElement.querySelector('.item-menu');document.querySelectorAll('.item-menu').forEach(other=>{if(other!==menu)other.hidden=true});menu.querySelectorAll('.item-option').forEach(option=>option.hidden=false);menu.hidden=!menu.hidden});
  document.querySelectorAll('.item-option').forEach(option=>option.onmousedown=event=>{event.preventDefault();const menu=option.closest('.item-menu'),side=menu.dataset.side,index=Number(menu.dataset.index);data[side][index].itemKey=option.dataset.key;menu.hidden=true;pointError='';recalculate().catch(error=>{pointError=error.message;render()})});
  document.querySelectorAll('.nature-select').forEach(select=>select.onchange=()=>{data[select.dataset.side][Number(select.dataset.index)].natureKey=select.value;pointError='';recalculate().catch(error=>{pointError=error.message;render()})});
  document.querySelectorAll('.ability-select').forEach(select=>select.onchange=()=>{data[select.dataset.side][Number(select.dataset.index)].abilityKey=select.value;pointError='';recalculate().catch(error=>{pointError=error.message;render()})});
  document.querySelectorAll('.form-button').forEach(button=>button.onclick=()=>{
    const side=button.dataset.side,index=Number(button.dataset.index);
    const pokemon=data[side][index],form=pokemon.formOptions.find(option=>option.key===button.dataset.form);
    pokemon.form=button.dataset.form;pokemon.abilityKey=form?.ability||'';pokemon.resetBuild=true;pointError='';
    recalculate().catch(error=>{pointError=error.message;render()});
  });
  document.querySelectorAll('.type-change-select').forEach(select=>select.onchange=()=>{data[select.dataset.side][Number(select.dataset.index)].typeOverride=select.value||null;recalculate().catch(error=>{pointError=error.message;render()})});
  document.querySelectorAll('.roster-select').forEach(input=>{
    const applyRoster=async()=>{
      const side=input.dataset.side,index=Number(input.dataset.index);
      const option=data.rosterOptions.find(o=>o.eligible!==false&&(o.name===input.value.trim()||o.key===input.value.trim()));
      if(!option){pointError='M-Bで使用できる候補から選択してください';render();return}
      const pokemon=data[side][index];
      const wasUnrecognized=side==='opponent'&&unrecognizedOpponentSlots.has(index);
      if(side==='opponent')unrecognizedOpponentSlots.delete(index);
      // An OCR failure still has an old Pokémon object behind its blank card.
      // Re-apply the complete build even if the manually selected key happens
      // to equal that hidden object's key.
      if(pokemon.rosterKey!==option.key||wasUnrecognized){
        pokemon.rosterKey=option.key;pokemon.form=option.defaultForm;pokemon.abilityKey='';pokemon.selectedMoves=null;pokemon.resetBuild=true;
        pointError='';
        render();
        try{await recalculate();if(side==='opponent')unrecognizedOpponentSlots.delete(index);render()}
        catch(error){pointError=error.message;render()}
      }else{pointError='';render()}
    };
    input.applyRoster=applyRoster;
    input.oninput=()=>clearTimeout(rosterTimer);
    input.onchange=()=>{clearTimeout(rosterTimer);applyRoster()};
    input.oncompositionend=()=>{clearTimeout(rosterTimer);applyRoster()};
    input.onkeydown=event=>{if(event.key==='Enter'){event.preventDefault();clearTimeout(rosterTimer);applyRoster()}};
  });
  document.querySelectorAll('.roster-apply').forEach(button=>button.onclick=()=>{
    const input=button.parentElement.querySelector('.roster-select');
    clearTimeout(rosterTimer);input.applyRoster();
  });
}
function bindConditions(){
  const battle=data.battle||(data.battle={weather:'none',field:'none',playerReflect:false,playerLightScreen:false,opponentReflect:false,opponentLightScreen:false});
  const weather=$('#weather-select'),field=$('#field-select');weather.value=battle.weather;field.value=battle.field;
  const toggles={playerReflect:'#player-reflect',playerLightScreen:'#player-light-screen',opponentReflect:'#opponent-reflect',opponentLightScreen:'#opponent-light-screen'};
  weather.onchange=()=>{battle.weather=weather.value;recalculate().catch(error=>{pointError=error.message;render()})};
  field.onchange=()=>{battle.field=field.value;recalculate().catch(error=>{pointError=error.message;render()})};
  Object.entries(toggles).forEach(([key,selector])=>{const input=$(selector);input.checked=!!battle[key];input.onchange=()=>{battle[key]=input.checked;recalculate().catch(error=>{pointError=error.message;render()})}});
}
function damageRows(moves,targetIndex,target){return moves.map((m,i)=>{
  const r=m.results[targetIndex];
  const remainMin=Math.max(0,target.hpPercent-r.high_percent), remainMax=Math.max(0,target.hpPercent-r.low_percent);
  const remainRange=Math.max(0,remainMax-remainMin), ko=remainMax<=0;
  const hpColor=remainMin>=50?'hp-high':remainMin>=20?'hp-mid':'hp-low';
  return `<div class="move-row"><div class="move-top"><span class="move-num">0${i+1}</span><div class="move-name"><b>${esc(m.name)}</b><span class="move-meta">${esc(m.typeName)}　${m.category}　威力 ${m.power||'—'}</span></div><span class="damage-value">${r.low_percent.toFixed(1)}–${r.high_percent.toFixed(1)}%<b>${r.low}–${r.high}</b></span><span class="move-meta">${r.effectiveness===0?'効果なし':r.effectiveness>1?'効果抜群':r.effectiveness<1?'いまひとつ':'等倍'}</span></div><div class="remaining-label"><span>攻撃後の残りHP</span><b class="${ko?'ko':hpColor}">${ko?'ひんし':`${remainMin.toFixed(1)}–${remainMax.toFixed(1)}%`}</b></div><div class="remaining-track ${hpColor}"><i class="remain-min" style="width:${remainMin}%"></i><i class="remain-range" style="left:${remainMin}%;width:${remainRange}%"></i><span class="remain-marker" style="left:${remainMax}%"></span></div></div>`;
}).join('')}
function matrixDamageCell(r,target,showRemaining=false){const remainMin=Math.max(0,target.hpPercent-r.high_percent),remainMax=Math.max(0,target.hpPercent-r.low_percent),range=Math.max(0,remainMax-remainMin),color=remainMin>=50?'hp-high':remainMin>=20?'hp-mid':'hp-low';return `<div class="matrix-cell result"><b>${r.low_percent.toFixed(1)}–${r.high_percent.toFixed(1)}%</b><small>${r.low}–${r.high}${showRemaining?`<br>残り ${remainMin.toFixed(1)}–${remainMax.toFixed(1)}%`:''}</small><div class="matrix-hp-track ${color}" title="攻撃後の残りHP ${remainMin.toFixed(1)}～${remainMax.toFixed(1)}%"><i class="remain-min" style="width:${remainMin}%"></i><i class="remain-range" style="left:${remainMin}%;width:${range}%"></i><span class="remain-marker" style="left:${remainMax}%"></span></div></div>`}
function render(){
  const player=data.player[data.activePlayer], opponent=data.opponent[data.activeOpponent];
  const activeMoves=(data.playerMoves&&data.playerMoves[data.activePlayer])||data.moves;
  const incomingMoves=(data.opponentMoves&&data.opponentMoves[data.activeOpponent])||[];
  $('#statuses').innerHTML=Object.entries(data.session).map(([k,v])=>`<div class="status"><i></i>${{capture:'キャプチャー',ocr:'OCR',log:'対戦ログ'}[k]}<b>${esc(v)}</b></div>`).join('');
  renderCapture();
  $('#player-card').innerHTML=pokemonCard(player,'player',data.activePlayer); $('#opponent-card').innerHTML=pokemonCard(opponent,'opponent',data.activeOpponent);
  bindPointInputs();
  $('#moves').innerHTML=damageRows(activeMoves,data.activeOpponent,opponent);
  $('#incoming-moves').innerHTML=damageRows(incomingMoves,data.activePlayer,player);
  const rosterSelect=(p,side,i,blank=false)=>{const listId=`roster-${side}-${i}`;return `<label class="roster-editor"><small>${blank?'手動で入力':i===(side==='player'?data.activePlayer:data.activeOpponent)?'場のポケモン':'控えを変更'}</small><input class="roster-select suggest-input" list="${listId}" data-side="${side}" data-index="${i}" value="${blank?'':esc(data.rosterOptions.find(o=>o.key===p.rosterKey)?.name||p.name)}" placeholder="${blank?'未判定（候補から選択）':''}" autocomplete="off" aria-label="${side==='player'?'自分':'相手'}のパーティ${i+1}匹目"><datalist id="${listId}">${data.rosterOptions.filter(o=>o.eligible!==false).map(o=>`<option value="${esc(o.name)}"></option>`).join('')}</datalist><button type="button" class="roster-apply" data-side="${side}" data-index="${i}">反映</button></label>`};
  $('#player-team').innerHTML=data.player.map((p,i)=>`<div class="team-slot"><button class="team-mon player-team-mon ${i===data.activePlayer?'active':''}" data-index="${i}">${icon(p,'team-icon')}<div><b>${esc(p.name)}</b><small>${p.types.map(t=>t.name).join(' / ')}　${i===data.activePlayer?'場':'控え'}</small></div><span class="roster-state">${i===data.activePlayer?'場に出ている':'控え'}</span></button>${rosterSelect(p,'player',i)}</div>`).join('');
  document.querySelectorAll('.player-team-mon').forEach(el=>el.onclick=()=>{const next=Number(el.dataset.index);if(next===data.activePlayer)return;data.player[data.activePlayer].typeOverride=null;data.activePlayer=next;recalculate().catch(error=>{pointError=error.message;render()})});
  $('#opponent-team').innerHTML=data.opponent.map((p,i)=>unrecognizedOpponentSlots.has(i)?`<div class="team-slot unrecognized-slot"><div class="team-mon empty-opponent"><span class="team-icon placeholder">?</span><div><b>未判定</b><small>画像から判別できませんでした</small></div></div>${rosterSelect(p,'opponent',i,true)}</div>`:`<div class="team-slot"><button class="team-mon opponent-team-mon ${i===data.activeOpponent?'active':''}" data-index="${i}">${icon(p,'team-icon')}<div><b>${esc(p.name)}</b><small>${p.types.map(t=>t.name).join(' / ')}　${i===data.activeOpponent?'場':'選出候補'}</small></div></button>${rosterSelect(p,'opponent',i)}</div>`).join('');
  document.querySelectorAll('.opponent-team-mon').forEach(el=>el.onclick=()=>{const next=Number(el.dataset.index);if(next===data.activeOpponent)return;data.opponent[data.activeOpponent].typeOverride=null;data.activeOpponent=next;recalculate().catch(error=>{pointError=error.message;render()})});
  bindBattleInputs();
  bindConditions();
  const head=`<div class="matrix-row"><div class="matrix-cell head">技 ＼ 相手PT</div>${data.opponent.map(p=>`<div class="matrix-cell head">${icon(p,'team-icon')}<br>${esc(p.name)}</div>`).join('')}</div>`;
  const rows=activeMoves.map(m=>`<div class="matrix-row"><div class="matrix-cell label">${esc(m.name)}</div>${m.results.map((r,i)=>matrixDamageCell(r,data.opponent[i])).join('')}</div>`).join('');
  $('#matrix').innerHTML=head+rows;
  const incomingHead=`<div class="matrix-row player-matrix-row"><div class="matrix-cell head">相手の技 ＼ 自分PT</div>${data.player.map(p=>`<div class="matrix-cell head">${icon(p,'team-icon')}<br>${esc(p.name)}<small>残HP ${p.hpPercent}%</small></div>`).join('')}</div>`;
  const incomingRows=incomingMoves.map(m=>`<div class="matrix-row player-matrix-row"><div class="matrix-cell label">${esc(m.name)}</div>${m.results.map((r,i)=>matrixDamageCell(r,data.player[i],true)).join('')}</div>`).join('');
  $('#incoming-matrix').innerHTML=incomingHead+incomingRows;
}
function renderCapture(){
  const signal=$('#capture-signal');if(!signal)return;
  if(captureProgress){
    const steps=['画像を読み込み','選出画面を検出','相手6枠を照合','PTへ反映'];
    signal.innerHTML=`<div class="capture-progress"><b>${esc(captureProgress.label)}</b><div class="capture-progress-track"><i style="width:${captureProgress.percent}%"></i></div><small>${steps.map((step,index)=>`<span class="${index<captureProgress.step?'done':index===captureProgress.step?'current':''}">${index<captureProgress.step?'✓':'○'} ${step}</span>`).join('')}</small></div>`;
    return;
  }
  if(!captureResult)return;
  const rows=(captureResult.matches||[]).map(m=>`<small>${m.slot}. ${esc(m.name)}　${Math.round(m.confidence*100)}%${m.accepted?'':'（未確定）'}</small>`).join('');
  signal.innerHTML=`${captureResult.preview?`<img class="capture-preview" src="${captureResult.preview}" alt="読み取ったOBS映像">`:''}<span>${captureResult.selectionScreen?'選出画面を検出':'選出画面を検出できません'}</span><div class="capture-matches">${rows}</div>${captureResult.savedPath?`<small class="capture-saved">カメラ画像を保存しました<br>${esc(captureResult.savedPath)}</small>`:''}`;
}
function bindCapture(){
  const button=$('#capture-start'),fileButton=$('#capture-file'),fileInput=$('#capture-file-input'),cameraSelect=$('#camera-select'),cameraRefresh=$('#camera-refresh');if(!button)return;
  const loadCameras=async()=>{cameraSelect.disabled=true;cameraSelect.innerHTML='<option value="">カメラを検索中…</option>';try{const response=await fetch('/api/cameras',{cache:'no-store'}),result=await response.json();if(!response.ok)throw new Error(result.error||'カメラ一覧を取得できません');cameraSelect.innerHTML=result.cameras.length?result.cameras.map(camera=>`<option value="${camera.index}">${esc(camera.name)}（番号 ${camera.index}）</option>`).join(''):'<option value="">利用可能なカメラなし</option>';button.disabled=!result.cameras.length}catch(error){cameraSelect.innerHTML='<option value="">カメラ検出エラー</option>';button.disabled=true;pointError=error.message;render()}finally{cameraSelect.disabled=false}};
  const applyResult=async result=>{
      captureResult=result;
      const accepted=(result.matches||[]).filter(m=>m.accepted&&m.key);
      unrecognizedOpponentSlots=new Set((result.matches||[]).filter(m=>!m.accepted||!m.key).map(m=>m.slot-1));
      if(result.selectionScreen&&accepted.length){accepted.forEach(m=>{const option=data.rosterOptions.find(o=>o.key===m.key);if(option){const p=data.opponent[m.slot-1];p.rosterKey=option.key;p.form=m.formKey||option.defaultForm;p.abilityKey='';p.selectedMoves=null;p.resetBuild=true}});data.activeOpponent=0;captureProgress={step:3,percent:88,label:'相手PTへ反映・再計算中…'};renderCapture();await recalculate();data.activeOpponent=0;captureProgress=null;data.session.capture='取得済み';data.session.ocr=`相手${accepted.length}/6体を反映`;render()}
      else{data.session.capture=result.selectionScreen?'取得済み':'画面不一致';data.session.ocr=`相手${accepted.length}/6体を判定`;render()}
  };
  const scan=async(endpoint,payload)=>{
    button.disabled=true;fileButton.disabled=true;data.session.capture='取得中';data.session.ocr='画像照合中';captureProgress={step:0,percent:12,label:'画像を読み込み中…'};renderCapture();
    const progressTimer=setTimeout(()=>{captureProgress={step:1,percent:42,label:'選出画面を検出・相手6枠を照合中…'};renderCapture()},250);
    try{
      const response=await fetch(endpoint,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
      const result=await response.json();if(!response.ok)throw new Error(result.error||'画像を取得できません');captureProgress={step:2,percent:76,label:'6枠の照合結果を確認中…'};renderCapture();await applyResult(result);
    }catch(error){captureProgress=null;captureResult={selectionScreen:false,matches:[],preview:null};data.session.capture='処理エラー';data.session.ocr='待機';pointError=error.message;render()}
    finally{clearTimeout(progressTimer);captureProgress=null;button.disabled=false;fileButton.disabled=false;button.textContent='選択したカメラを読み取る';renderCapture()}
  };
  button.onclick=()=>{if(cameraSelect.value===''){pointError='読み取るカメラを選択してください';render();return}button.textContent='読み取り中…';scan('/api/capture/scan',{cameraIndex:Number(cameraSelect.value)})};
  cameraRefresh.onclick=loadCameras;
  // Keep the picker invocation directly inside the user click handler. Some
  // Chromium builds ignore click() on an input with the hidden attribute.
  fileButton.onclick=()=>{
    try{
      if(typeof fileInput.showPicker==='function') fileInput.showPicker();
      else fileInput.click();
    }catch(error){ fileInput.click(); }
  };
  fileInput.onchange=()=>{const file=fileInput.files?.[0];if(!file)return;if(file.size>5_500_000){pointError='画像は5.5MB以下にしてください';render();return}const reader=new FileReader();reader.onload=()=>scan('/api/capture/image',{image:reader.result});reader.onerror=()=>{pointError='画像を読み込めません';render()};reader.readAsDataURL(file);fileInput.value=''};
  loadCameras();
}
async function pokemonOptions(rosterKey,formKey=''){const query=new URLSearchParams({rosterKey});if(formKey)query.set('formKey',formKey);const response=await fetch(`/api/pokemon-options?${query}`);const result=await response.json();if(!response.ok)throw new Error(result.error||'ポケモン情報を取得できません');return result.pokemon}
function partyRecord(p){return {rosterKey:p.rosterKey,form:p.form,abilityKey:p.abilityKey,itemKey:p.itemKey,natureKey:p.natureKey,selectedMoves:[...p.selectedMoves],statPoints:Object.fromEntries(Object.entries(p.stats).map(([key,value])=>[key,value.point]))}}
function selectOptions(options,value,label='name'){return options.map(o=>`<option value="${esc(o.key)}" ${o.key===value?'selected':''}>${esc(o[label]||o.name||o.key)}</option>`).join('')}
function partySuggest(cls,index,options,value,label='name',slot=''){const current=options.find(o=>o.key===value),listId=`party-${cls}-${index}-${slot||0}`;return `<input class="${cls} party-suggest" data-index="${index}" ${slot!==''?`data-slot="${slot}"`:''} list="${listId}" value="${esc(current?.[label]||current?.name||value||'')}" autocomplete="off"><datalist id="${listId}">${options.map(o=>`<option value="${esc(o[label]||o.name||o.key)}"></option>`).join('')}</datalist>`}
function partyPointControl(index,key,label,value){return `<div class="party-point-stat"><small>${label}</small><div class="party-point-stepper"><button type="button" class="party-point-step" data-index="${index}" data-stat="${key}" data-delta="-1">−</button><input class="party-point" data-index="${index}" data-stat="${key}" type="number" min="0" max="32" value="${value}"><button type="button" class="party-point-step" data-index="${index}" data-stat="${key}" data-delta="1">＋</button></div><div class="party-point-quick"><button type="button" data-index="${index}" data-stat="${key}" data-value="0">最小</button><button type="button" data-index="${index}" data-stat="${key}" data-value="32">最大</button></div></div>`}
function renderPartyEditor(){
  $('#party-editor').innerHTML=partyDraft.map((p,index)=>{const total=Object.values(p.stats).reduce((sum,v)=>sum+v.point,0);return `<article class="party-edit-card"><div class="party-card-title"><span>0${index+1}</span>${icon(p,'team-icon')}<b>${esc(p.name)}</b></div><label>ポケモン${partySuggest('party-species',index,data.rosterOptions,p.rosterKey)}</label><label>フォルム<select class="party-form" data-index="${index}">${selectOptions(p.formOptions||[],p.form)}</select></label><label>特性${partySuggest('party-ability',index,p.abilityOptions||[],p.abilityKey,'name_ja')}</label><label>持ち物${partySuggest('party-item',index,p.itemOptions||[],p.itemKey)}</label><label>性格${partySuggest('party-nature',index,p.natureOptions||[],p.natureKey)}</label><div class="party-points"><small>能力ポイント</small>${[['hp','HP'],['atk','攻撃'],['def','防御'],['spa','特攻'],['spd','特防'],['spe','素早さ']].map(([key,label])=>partyPointControl(index,key,label,p.stats[key].point)).join('')}<b class="${total>66?'party-point-over':''}">合計 ${total} / 66</b></div><div class="party-moves"><small>技</small>${moveSlots(p).map((move,slot)=>partySuggest('party-move',index,p.moveOptions,move,'name',slot)).join('')}</div></article>`}).join('');
  document.querySelectorAll('.party-species').forEach(input=>{const apply=async()=>{const option=data.rosterOptions.find(o=>o.name===input.value||o.key===input.value);if(!option)return;try{partyDraft[Number(input.dataset.index)]=await pokemonOptions(option.key);renderPartyEditor()}catch(error){$('#party-message').textContent=error.message}};input.onchange=apply;input.oninput=()=>{if(data.rosterOptions.some(o=>o.name===input.value||o.key===input.value))apply()}});
  document.querySelectorAll('.party-form').forEach(select=>select.onchange=async()=>{const i=Number(select.dataset.index);try{partyDraft[i]=await pokemonOptions(partyDraft[i].rosterKey,select.value);renderPartyEditor()}catch(error){$('#party-message').textContent=error.message}});
  const bindSuggested=(selector,key,optionsKey,label='name')=>document.querySelectorAll(selector).forEach(input=>input.onchange=()=>{const p=partyDraft[Number(input.dataset.index)],option=(p[optionsKey]||[]).find(o=>(o[label]||o.name||o.key)===input.value||o.key===input.value);if(option){p[key]=option.key;input.value=option[label]||option.name||option.key}else{$('#party-message').textContent='候補から選択してください'}});
  bindSuggested('.party-ability','abilityKey','abilityOptions','name_ja');bindSuggested('.party-item','itemKey','itemOptions');bindSuggested('.party-nature','natureKey','natureOptions');
  document.querySelectorAll('.party-move').forEach(input=>input.onchange=()=>{const p=partyDraft[Number(input.dataset.index)],option=p.moveOptions.find(o=>o.name===input.value||o.key===input.value);if(option){p.selectedMoves=moveSlots(p);p.selectedMoves[Number(input.dataset.slot)]=option.key;input.value=option.name}else{$('#party-message').textContent='覚える技の候補から選択してください'}});
  const setPartyPoint=(index,stat,value)=>{if(Number.isInteger(value)&&value>=0&&value<=32){partyDraft[index].stats[stat].point=value;renderPartyEditor()}else{$('#party-message').textContent='能力ポイントは0～32で入力してください'}};
  document.querySelectorAll('.party-point').forEach(input=>input.onchange=()=>setPartyPoint(Number(input.dataset.index),input.dataset.stat,Number(input.value)));
  document.querySelectorAll('.party-point-step').forEach(button=>button.onclick=()=>{const index=Number(button.dataset.index),stat=button.dataset.stat,current=partyDraft[index].stats[stat].point;setPartyPoint(index,stat,Math.max(0,Math.min(32,current+Number(button.dataset.delta))))});
  document.querySelectorAll('.party-point-quick button').forEach(button=>button.onclick=()=>setPartyPoint(Number(button.dataset.index),button.dataset.stat,Number(button.dataset.value)));
}
function refreshPartyLists(){const options=savedParties.map(p=>`<option value="${esc(p.name)}">${esc(p.name)}</option>`).join('');$('#party-saved').innerHTML='<option value="">登録済みPTを選択</option>'+options;$('#party-load-select').innerHTML='<option value="">選択してください</option>'+options}
async function loadParties(){const response=await fetch('/api/parties',{cache:'no-store'}),result=await response.json();savedParties=result.parties||[];refreshPartyLists()}
async function hydrateParty(records){return Promise.all(records.map(async record=>{const p=await pokemonOptions(record.rosterKey,record.form);p.abilityKey=record.abilityKey;p.itemKey=record.itemKey;p.natureKey=record.natureKey;p.selectedMoves=[...record.selectedMoves];if(record.statPoints)Object.entries(record.statPoints).forEach(([key,value])=>{if(p.stats[key])p.stats[key].point=value});return p}))}
function bindPartyManagement(){
  const show=page=>{$('#calc-page').hidden=page!=='calc';$('#party-page').hidden=page!=='parties';$('#nav-calc').classList.toggle('active',page==='calc');$('#nav-parties').classList.toggle('active',page==='parties')};
  $('#nav-calc').onclick=()=>show('calc');$('#nav-parties').onclick=()=>show('parties');
  $('#party-new').onclick=()=>{$('#party-name').value='';partyDraft=data.player.map(p=>structuredClone(p));renderPartyEditor();$('#party-message').textContent='新しいPTを編集できます'};
  $('#party-edit-load').onclick=async()=>{const party=savedParties.find(p=>p.name===$('#party-saved').value);if(!party)return;try{partyDraft=await hydrateParty(party.pokemon);$('#party-name').value=party.name;renderPartyEditor()}catch(error){$('#party-message').textContent=error.message}};
  $('#party-save').onclick=async()=>{try{const party={name:$('#party-name').value,pokemon:partyDraft.map(partyRecord)},response=await fetch('/api/parties/save',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({party})}),result=await response.json();if(!response.ok)throw new Error(result.error||'保存できません');savedParties=result.parties;refreshPartyLists();$('#party-message').textContent='PTをファイルへ保存しました'}catch(error){$('#party-message').textContent=error.message}};
  $('#party-delete').onclick=async()=>{const name=$('#party-saved').value;if(!name)return;const response=await fetch('/api/parties/delete',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name})}),result=await response.json();savedParties=result.parties||[];refreshPartyLists();$('#party-message').textContent='PTを削除しました'};
  $('#party-load-button').onclick=async()=>{
    const button=$('#party-load-button'),status=$('#party-load-status');
    const party=savedParties.find(p=>p.name===$('#party-load-select').value);
    if(!party){status.textContent='PTを選択してください';return}
    button.disabled=true;button.textContent='読込中…';status.textContent='6体を読み込んでいます';
    try{
      const loadedPlayer=await hydrateParty(party.pokemon);
      if(loadedPlayer.length!==6)throw new Error('登録PTは6体必要です');
      loadedPlayer.forEach(p=>{p.typeOverride=null});
      data.player=loadedPlayer;data.activePlayer=0;pointError='';
      await recalculate();
      status.textContent=`「${party.name}」を場・控えへ反映しました`;
      render();
    }catch(error){pointError=error.message;status.textContent=`読込失敗: ${error.message}`;render()}
    finally{button.disabled=false;button.textContent='呼び出す'}
  };
  partyDraft=data.player.map(p=>structuredClone(p));renderPartyEditor();loadParties();
}
fetch('/api/state').then(r=>r.json()).then(x=>{data=x;render();bindCapture();bindPartyManagement()}).catch(e=>{document.body.innerHTML=`<pre>起動エラー: ${esc(e)}</pre>`});
