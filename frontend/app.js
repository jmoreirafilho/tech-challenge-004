const el = id => document.getElementById(id);
const severidades = {baixa:'Baixa',media:'Média',alta:'Alta'};
const atividades = {parado:'Parado',andando:'Andando',correndo:'Correndo',em_movimento:'Em movimento',aquecendo:'Histórico insuficiente'};
const classes = {person:'Pessoa',bicycle:'Bicicleta',car:'Carro',motorcycle:'Moto',bus:'Ônibus',truck:'Caminhão',backpack:'Mochila',handbag:'Bolsa',suitcase:'Mala',bottle:'Garrafa',chair:'Cadeira'};
let analiseAtual = null;
let paginaAtual = 1;
let pedidoTrajetorias = 0;
let trajetoriasCarregadas = false;
function texto(tag,value,classe){const node=document.createElement(tag);node.textContent=value;if(classe)node.className=classe;return node;}
async function resposta(response){const data=await response.json();if(!response.ok)throw Error(data.detail||'Falha na comunicação.');return data;}
function segundos(valor){return `${Number(valor||0).toLocaleString('pt-BR',{minimumFractionDigits:1,maximumFractionDigits:1})} s`;}
function linhaMetrica(nome,valor){const linha=texto('div','','metric-row');linha.append(texto('span',nome),texto('strong',valor));return linha;}
function mudarAba(nome,focar=false){
  document.querySelectorAll('[role=tab]').forEach(tab=>{const ativo=tab.dataset.aba===nome;tab.setAttribute('aria-selected',String(ativo));tab.tabIndex=ativo?0:-1;if(ativo&&focar)tab.focus();el('painel-'+tab.dataset.aba).hidden=!ativo;});
  if(nome!=='video')el('player').pause();
  if(nome==='trajetorias'&&!trajetoriasCarregadas)carregarTrajetorias(1);
}
const tabs=[...document.querySelectorAll('[role=tab]')];
tabs.forEach((tab,index)=>{
  tab.addEventListener('click',()=>mudarAba(tab.dataset.aba));
  tab.addEventListener('keydown',event=>{
    let proximo;
    if(event.key==='ArrowRight')proximo=(index+1)%tabs.length;
    if(event.key==='ArrowLeft')proximo=(index+tabs.length-1)%tabs.length;
    if(event.key==='Home')proximo=0;
    if(event.key==='End')proximo=tabs.length-1;
    if(proximo!==undefined){event.preventDefault();mudarAba(tabs[proximo].dataset.aba,true);}
  });
});
el('form').addEventListener('submit',async event=>{
  event.preventDefault();
  el('analisar').disabled=true;el('resultado').hidden=true;el('progresso').hidden=false;el('progresso').value=0;
  el('player').pause();analiseAtual=null;pedidoTrajetorias++;el('status').textContent='Enviando vídeo…';
  try{
    const data=await resposta(await fetch('/api/analises',{method:'POST',body:new FormData(el('form'))}));
    await acompanhar(data.id);
  }catch(error){el('status').textContent=error.message;}
  finally{el('analisar').disabled=false;el('progresso').hidden=true;}
});
async function acompanhar(id){
  while(true){
    const data=await resposta(await fetch(`/api/analises/${id}`));
    el('progresso').value=data.progresso;el('status').textContent=`Análise ${data.progresso}% · Aguarde o processamento dos frames.`;
    if(data.estado==='erro')throw Error(data.erro);
    if(data.estado==='concluido'){mostrar(id,data.resumo);return;}
    await new Promise(resolve=>setTimeout(resolve,1500));
  }
}
function mostrar(id,r){
  analiseAtual=id;trajetoriasCarregadas=false;paginaAtual=1;
  el('resultado').hidden=false;el('status').textContent=`Análise concluída · ${r.frames} frames em ${r.processamento_s}s de processamento.`;
  el('player').src=`/api/analises/${id}/arquivos/anotado.mp4`;mudarAba('video');
  el('stats').replaceChildren();
  for(const [valor,label] of [[r.pessoas_unicas,'Qtd. pessoas'],[r.pico_pessoas,'Pico de pessoas simultâneas'],[r.eventos.length,'Qtd. alertas']]){
    const box=texto('div','');box.append(texto('strong',valor),texto('span',label));el('stats').append(box);
  }
  for(const [idGrupo,dados] of [['atividades-pessoas',r.atividades_pessoas_segundos],['atividades-objetos',r.atividades_objetos_segundos]]){
    el(idGrupo).replaceChildren(...Object.entries(dados).map(([k,v])=>linhaMetrica(atividades[k]||k,segundos(v))));
  }
  el('tipos-alertas').replaceChildren();
  const nomes={};
  for(const alerta of r.catalogo_alertas){
    nomes[alerta.tipo]=alerta.nome;
    const bloco=texto('div','','alert-rule');const titulo=texto('div','','alert-heading');
    titulo.append(texto('h3',alerta.nome),texto('strong',`${alerta.quantidade} ocorrência${alerta.quantidade===1?'':'s'}`));
    bloco.append(titulo,texto('span',`Severidade ${severidades[alerta.severidade].toLowerCase()}`,'badge '+alerta.severidade),texto('p',alerta.regra));el('tipos-alertas').append(bloco);
  }
  el('severidades').replaceChildren(...Object.entries(severidades).map(([k,nome])=>linhaMetrica(nome,r.severidades[k]||0)));
  el('insights').replaceChildren(...r.insights.map(v=>texto('li',v)));
  el('relatorio-resumo').replaceChildren(
    linhaMetrica('Duração do vídeo',segundos(r.duracao_s)),linhaMetrica('Qtd. pessoas (estimativa)',r.pessoas_unicas),
    linhaMetrica('Pico de pessoas simultâneas',r.pico_pessoas),linhaMetrica('Qtd. alertas',r.eventos.length),linhaMetrica('Cenas identificadas',r.cenas));
  const c=r.configuracao;
  el('configuracao').textContent=`Configuração: janela de movimento de ${c.janela}s; calibração de ${c.calibracao}s por cena; intervalo mínimo de ${c.intervalo_alerta}s entre alertas do mesmo tipo para o mesmo acompanhamento.`;
  el('dados-json').textContent=JSON.stringify(r,null,2);
  el('eventos').replaceChildren();
  for(const e of r.eventos){
    const tr=document.createElement('tr');const td=document.createElement('td');const b=texto('button',segundos(e.tempo_s),'time-link');
    b.type='button';b.onclick=()=>{mudarAba('video',true);el('player').currentTime=e.tempo_s;el('player').focus();el('player').scrollIntoView({block:'center'});};
    td.append(b);const severidade=document.createElement('td');severidade.append(texto('span',severidades[e.severidade]||e.severidade,'badge '+e.severidade));
    tr.append(td,texto('td',`${classes[e.classe]||e.classe} #${e.id}`),texto('td',nomes[e.tipo]||e.tipo),severidade);el('eventos').append(tr);
  }
  if(!r.eventos.length){const tr=document.createElement('tr');const td=texto('td','Nenhum alerta segundo os limites configurados.');td.colSpan=4;tr.append(td);el('eventos').append(tr);}
  el('trajetorias').replaceChildren();el('trajetorias-status').textContent='';el('pagina-atual').textContent='';
}
async function carregarTrajetorias(pagina){
  if(!analiseAtual)return;
  const id=analiseAtual;const pedido=++pedidoTrajetorias;
  el('trajetorias-status').textContent='Carregando trajetórias…';el('pagina-anterior').disabled=true;el('pagina-proxima').disabled=true;
  try{
    const dados=await resposta(await fetch(`/api/analises/${id}/trajetorias?pagina=${pagina}`));
    if(pedido!==pedidoTrajetorias||id!==analiseAtual)return;
    paginaAtual=pagina;trajetoriasCarregadas=true;el('trajetorias').replaceChildren();
    for(const l of dados.linhas){const tr=document.createElement('tr');tr.append(...[l.frame,l.tempo_s,'#'+l.id,classes[l.classe]||l.classe,`${(Number(l.confianca)*100).toFixed(1)}%`,[l.x1,l.y1,l.x2,l.y2].join(', '),atividades[l.atividade]||l.atividade,l.velocidade_alturas_s].map(v=>texto('td',v)));el('trajetorias').append(tr);}
    el('trajetorias-status').textContent=dados.linhas.length?`${dados.linhas.length} registros nesta página.`:'Nenhuma trajetória registrada.';
    el('pagina-atual').textContent=`Página ${pagina}`;el('pagina-anterior').disabled=pagina===1;el('pagina-proxima').disabled=!dados.tem_proxima;
  }catch(error){if(pedido===pedidoTrajetorias){trajetoriasCarregadas=false;el('trajetorias-status').textContent=error.message+' Reabra a aba para tentar novamente.';}}
}
el('pagina-anterior').onclick=()=>carregarTrajetorias(paginaAtual-1);
el('pagina-proxima').onclick=()=>carregarTrajetorias(paginaAtual+1);
