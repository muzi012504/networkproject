"""NetScope UI: read-only dashboard for live-network-monitor."""
import argparse
from datetime import datetime, timezone
from html import escape
import ipaddress
import json
import math
from pathlib import Path
import pandas as pd
import streamlit as st
from streamlit.components.v1 import html

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--data-dir', type=Path, default=Path(__file__).resolve().parent / 'data')
DATA = parser.parse_args().data_dir.resolve()
STATES = {'online':'已发现','not_seen':'本轮未发现','not_detected':'连续未发现','unconfirmed':'未确认'}
ICMP = {'reply':'有应答','no_reply':'无应答','timeout':'超时','error':'探测错误'}
ALERT_TYPES = {'high_rtt':'往返时延超限','high_jitter':'时延波动超限','high_loss':'丢包率超限','icmp_unanswered':'控制报文无应答','not_detected':'连续未发现设备'}
METRICS = {'rtt_ms':'平均往返时延（毫秒）','jitter_ms':'时延标准差（毫秒）','loss_pct':'丢包率（%）'}
SUMMARY = {'ip':'设备地址','samples':'测量次数','icmp_replies':'有效时延样本数','avg_rtt_ms':'平均往返时延（毫秒）','avg_jitter_ms':'平均时延波动（毫秒）','avg_loss_pct':'平均丢包率（%）','health_score':'健康评分（分）'}
ROLES = {'gateway':'网关','router':'路由器','switch':'交换机','collector':'采集机','local':'本机','host':'主机','server':'服务器','client':'客户端','desktop':'台式机','laptop':'笔记本电脑','phone':'手机','printer':'打印机','unknown':'未知','access point':'无线接入点','firewall':'防火墙'}
ALERT_MESSAGES = {'high_rtt':'往返时延超过阈值','high_jitter':'往返时延波动超过阈值','high_loss':'控制报文丢包率超过阈值','icmp_unanswered':'地址解析已发现设备，但控制报文未取得应答','not_detected':'连续三轮未发现设备'}

def role_label(value):
    if pd.isna(value) or not str(value).strip():
        return '未知'
    return ROLES.get(str(value).strip().lower(), str(value))

def beijing_time(series):
    return pd.to_datetime(series, utc=True, errors='coerce').dt.tz_convert('Asia/Shanghai').dt.strftime('%Y-%m-%d %H:%M:%S')

st.set_page_config(page_title='局域网实时监控平台', page_icon='🌐', layout='wide', initial_sidebar_state='expanded')
st.markdown('''<style>
[data-testid="stSidebarCollapsedControl"], [data-testid="collapsedControl"], [data-testid="stSidebarCollapseButton"] {visibility:visible!important;opacity:1!important}
.stApp {background:radial-gradient(ellipse at top right,#14263c 0%,#080f1e 48%);color:#e2e8f0}
[data-testid="stSidebar"] {background:#0c1627;border-right:1px solid #24344a}
.block-container {padding:3.8rem clamp(1rem,3vw,2.75rem) 2rem;max-width:1500px}
[data-testid="stMainMenu"], [data-testid="stToolbarActions"], [data-testid="stStatusWidget"], #MainMenu, footer {display:none!important}
html,body,.stApp {font-family:system-ui,"Microsoft YaHei","PingFang SC","Noto Sans CJK SC",sans-serif}
[data-testid="stSidebar"] [role="radiogroup"] {gap:5px}
[data-testid="stSidebar"] [role="radiogroup"] label {padding:10px 12px;border-radius:10px}
[data-testid="stSidebar"] [role="radiogroup"] label:hover {background:#17283d}
[data-testid="stMetricLabel"] p {white-space:normal;line-height:1.45}
[data-testid="stMetricValue"] {font-size:clamp(1.3rem,2vw,2rem);overflow-wrap:anywhere;white-space:normal}
[data-testid="stMetricValue"] > div {overflow-wrap:anywhere;white-space:normal}
[data-testid="stHorizontalBlock"] {gap:1rem}
@media(max-width:760px){[data-testid="stHorizontalBlock"]{flex-wrap:wrap}[data-testid="stHorizontalBlock"] > [data-testid="stColumn"]{min-width: min(100%,220px);flex:1 1 220px!important}.ns-title{font-size:25px!important}.ns-hero{padding:18px!important}}

[data-testid="stMetric"] {background:#111d30;border:1px solid #26374e;border-radius:16px;padding:20px;min-height:110px}
[data-testid="stMetricValue"] {color:#7dd3fc;font-weight:650}
[data-testid="stDataFrame"] {border:1px solid #26374e;border-radius:12px;overflow:hidden}
[data-testid="stSidebar"] label {padding:6px 0}
.ns-hero {padding:25px 28px;background:linear-gradient(110deg,#132b44,#111d30);border:1px solid #29445f;border-radius:18px;margin-bottom:6px}
.ns-kicker {color:#38bdf8;font-size:12px;letter-spacing:1px;font-weight:700}
.ns-title {font-size:32px;font-weight:750;margin:8px 0;color:#f1f5f9}
.ns-sub {color:#94a3b8;font-size:14px}
.ns-meta {display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:14px;margin-top:18px}.ns-meta span {display:block;color:#94a3b8;font-size:13px}.ns-meta b {display:block;color:#f1f5f9;font-size:17px;margin-top:5px;overflow-wrap:anywhere}
</style>''', unsafe_allow_html=True)

with st.sidebar:
    st.markdown('### 🌐 局域网监控平台')
    st.divider()
    page = st.radio('监控中心', ['系统概览','设备列表','网络拓扑','性能监测','历史分析','告警中心'], label_visibility='collapsed')
    st.divider()
    st.caption('每 10 秒读取最新采集快照')

def load_json(name):
    try:
        return json.loads((DATA / name).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None

def frame(rows, columns):
    return pd.DataFrame(rows).reindex(columns=columns)

def ipkey(value):
    try: return int(ipaddress.IPv4Address(value))
    except (ValueError, TypeError): return 2**32

def sort_ips(df):
    return df.sort_values('ip', key=lambda s:s.map(ipkey)) if not df.empty else df

def fmt(value, digits=3):
    return '—' if pd.isna(value) else f'{value:.{digits}f}'

def table(df):
    # 自定义中文表格，避免 Streamlit 内置英文列菜单。
    cols = [str(c) for c in df.columns]
    rows = df.astype(object).where(pd.notna(df), None).values.tolist()
    payload = json.dumps({'cols': cols, 'rows': rows}, ensure_ascii=False, default=str).replace('<', '\\u003c')
    height = min(560, max(220, 125 + len(rows)*42))
    template = r'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><style>
    *{box-sizing:border-box}body{margin:0;color:#e2e8f0;font:14px system-ui,"Microsoft YaHei","PingFang SC","Noto Sans CJK SC",sans-serif;background:#111d30} .tools{display:flex;flex-wrap:wrap;gap:8px;padding:10px;align-items:center} input,button,select{background:#17263a;color:#e2e8f0;border:1px solid #34465e;border-radius:7px;padding:8px;font:inherit} input{flex:1 1 140px;min-width:100px}button{cursor:pointer}button:hover{background:#24415b} .wrap{overflow:auto;max-height:calc(100vh - 102px);border:1px solid #26374e;border-radius:8px}table{border-collapse:collapse;width:100%;white-space:nowrap}th,td{padding:10px 12px;text-align:left;border-bottom:1px solid #26374e}th{position:sticky;top:0;background:#18283d;z-index:1;color:#a5d8f5;cursor:pointer}tr:hover td{background:#182b40} .count{color:#94a3b8;font-size:12px} .menu{position:fixed;z-index:5;background:#17263a;border:1px solid #41536b;border-radius:8px;padding:5px;box-shadow:0 8px 25px #0008;min-width:150px;max-height:calc(100vh - 10px);overflow:auto}.menu button{display:block;width:100%;text-align:left;border:0} .menu[hidden],.dialog[hidden]{display:none}.dialog{position:fixed;inset:0;background:#0009;z-index:20;display:grid;place-items:center}.panel{background:#17263a;border:1px solid #41536b;border-radius:12px;padding:18px;min-width:240px;max-width:95%;max-height:95%;overflow:auto}.panel h3{margin:0 0 12px}.panel p{margin:8px 0}.panel button{margin-top:12px}
    </style><div class="tools"><input id="q" aria-label="搜索表格内容" placeholder="搜索表格内容"><button id="reset">恢复默认</button><button id="download">下载表格</button><span class="count" id="count"></span></div><div class="wrap"><table><thead></thead><tbody></tbody></table></div><div id="menu" class="menu" hidden></div><div id="stats" class="dialog" hidden><section class="panel" role="dialog" aria-label="列统计"><h3 id="stats-title"></h3><div id="stats-body"></div><button id="stats-close">关闭</button></section></div><script>
    const data=PAYLOAD;let order=null,dir=1,hidden=new Set(),pinned=null;const q=document.querySelector('#q'),menu=document.querySelector('#menu');
    function el(tag,text){const e=document.createElement(tag);e.textContent=text;return e}function filtered(){let r=data.rows.filter(row=>row.some(v=>String(v??'').toLowerCase().includes(q.value.toLowerCase())));if(order!==null)r.sort((a,b)=>{let x=a[order],y=b[order];if(x==null)return y==null?0:1;if(y==null)return -1;return dir*(typeof x==='number'&&typeof y==='number'?x-y:String(x).localeCompare(String(y),'zh-CN',{numeric:true}));});return r}function indices(){let i=data.cols.map((_,i)=>i).filter(i=>!hidden.has(i));return pinned!==null&&i.includes(pinned)?[pinned,...i.filter(x=>x!==pinned)]:i}function render(){let ix=indices(),r=filtered(),head=document.querySelector('thead'),body=document.querySelector('tbody');head.replaceChildren();body.replaceChildren();let tr=document.createElement('tr');ix.forEach(i=>{let th=el('th',data.cols[i]+(order===i?(dir===1?' ↑':' ↓'):'  ▾'));th.onclick=e=>openMenu(e,i);if(i===pinned){th.style.left='0';th.style.zIndex='3'}tr.append(th)});head.append(tr);r.forEach(row=>{let tr=document.createElement('tr');ix.forEach(i=>{let td=el('td',row[i]??'—');if(i===pinned){td.style.position='sticky';td.style.left='0';td.style.background='#111d30'}tr.append(td)});body.append(tr)});if(!r.length){let tr=document.createElement('tr'),td=el('td','没有符合条件的记录');td.colSpan=Math.max(1,ix.length);tr.append(td);body.append(tr)}document.querySelector('#count').textContent=`共 ${r.length} 条`}
    function showStats(name,a,n){document.querySelector('#stats-title').textContent=name+' · 列统计';let b=document.querySelector('#stats-body');b.replaceChildren();let lines=['有效记录：'+a.length,'不同值数量：'+new Set(a).size];if(n.length){lines.push('最小值：'+Math.min(...n),'最大值：'+Math.max(...n),'平均值：'+(n.reduce((a,b)=>a+b,0)/n.length).toFixed(3))}lines.forEach(t=>b.append(el('p',t)));document.querySelector('#stats').hidden=false}document.querySelector('#stats-close').onclick=()=>document.querySelector('#stats').hidden=true;document.addEventListener('keydown',e=>{if(e.key==='Escape'){menu.hidden=true;document.querySelector('#stats').hidden=true}});function openMenu(e,i){e.stopPropagation();menu.replaceChildren();const actions=[['升序排列',()=>{order=i;dir=1}],['降序排列',()=>{order=i;dir=-1}],['查看统计',()=>{let a=filtered().map(r=>r[i]).filter(v=>v!=null),n=a.filter(v=>typeof v==='number');showStats(data.cols[i],a,n)}],['自动调整列宽',()=>{document.querySelector('table').style.width='max-content'}],[pinned===i?'取消固定列':'固定列',()=>{pinned=pinned===i?null:i}],['隐藏列',()=>{if(indices().length>1)hidden.add(i)}]];actions.forEach(([label,fn])=>{let b=el('button',label);b.onclick=()=>{fn();menu.hidden=true;render()};menu.append(b)});menu.hidden=false;menu.style.left=Math.max(0,Math.min(e.clientX,innerWidth-menu.offsetWidth-5))+'px';menu.style.top=Math.max(0,Math.min(e.clientY,innerHeight-menu.offsetHeight-5))+'px'}document.addEventListener('click',()=>menu.hidden=true);q.oninput=render;document.querySelector('#reset').onclick=()=>{q.value='';order=null;dir=1;hidden.clear();pinned=null;document.querySelector('table').style.width='100%';render()};document.querySelector('#download').onclick=()=>{let ix=indices(),csv=[ix.map(i=>data.cols[i]),...filtered().map(r=>ix.map(i=>r[i]))].map(r=>r.map(v=>'"'+String(v??'').replaceAll('"','""')+'"').join(',')).join('\r\n');let a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['\ufeff',csv],{type:'text/csv;charset=utf-8'}));a.download='监控数据.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)};render();</script></html>'''
    html(template.replace('PAYLOAD', payload, 1), height=height, scrolling=False)

def topology_view(topology, local_ip):
    nodes = topology.get('nodes', [])
    center = topology.get('center')
    outer = [n for n in nodes if n['id'] != center]
    rings = max(1, math.ceil(len(outer)/16))
    radius = max(190, rings*100)
    mid = radius+95
    pos = {center:(mid,mid)}
    for i,n in enumerate(outer):
        ring, slot = divmod(i,16)
        count = min(16,len(outer)-ring*16)
        angle = 2*math.pi*slot/count-math.pi/2
        r = radius-ring*100
        pos[n['id']] = (mid+r*math.cos(angle),mid+r*math.sin(angle))
    lines=[]; marks=[]
    for edge in topology.get('edges',[]):
        if edge['source'] not in pos or edge['target'] not in pos: continue
        x,y=pos[edge['source']]; a,b=pos[edge['target']]
        lines.append(f'<line x1="{x}" y1="{y}" x2="{a}" y2="{b}"/>')
    for n in nodes:
        x,y=pos[n['id']]; ip=escape(str(n['id'])); label=escape(str(n.get('label') or ip)); role=escape(role_label(n.get('role'))); mac=escape(str(n.get('mac') or '未知'))
        color='#38bdf8' if n['id']==center else '#a78bfa' if n['id']==local_ip else '#34d399'
        if n.get('status')!='online': color='#94a3b8'
        r=19 if n['id']==center else 12
        marks.append(f'<g><title>名称：{label}　设备地址：{ip}　角色：{role}　硬件地址：{mac}</title><circle cx="{x}" cy="{y}" r="{r+6}" fill="{color}" opacity=".12"/><circle cx="{x}" cy="{y}" r="{r}" fill="#111d30" stroke="{color}" stroke-width="2"/><circle cx="{x}" cy="{y}" r="4" fill="{color}"/><text x="{x}" y="{y+r+17}">{ip}</text></g>')
    return f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><style>body{{margin:0;background:#111d30;color:#cbd5e1;font:13px system-ui}}svg{{width:100%;height:510px;display:block}}line{{stroke:#36536c;stroke-width:1.5}}text{{fill:#cbd5e1;text-anchor:middle;font-size:11px}}g:hover circle{{stroke-width:4}} </style><svg viewBox="0 0 {mid*2} {mid*2}" preserveAspectRatio="xMidYMid meet">{''.join(lines)}{''.join(marks)}</svg></html>'''

def show_topology(snapshot, run):
    topo=snapshot.get('topology') or {}
    if not topo.get('nodes'):
        st.info('暂无拓扑数据。'); return
    html(topology_view(topo,run.get('local_ip')),height=515,scrolling=False)
    st.caption('蓝色：中心节点　　紫色：本机　　绿色：已发现设备　　灰色：未确认。连线仅表示逻辑分组，不代表物理链路。')
    nodes={n['id']:n for n in topo['nodes']}
    selected=st.selectbox('查看节点详情', sorted(nodes,key=ipkey),key='topo_node',placeholder='请选择节点')
    n=nodes[selected]
    c=st.columns(3)
    c[0].metric('节点地址',selected); c[1].metric('设备角色',role_label(n.get('role'))); c[2].metric('发现状态',STATES.get(n.get('status'),'未知'))
    st.caption(f"名称：{n.get('label') or selected}　|　硬件地址：{n.get('mac') or '未知'}")
    if snapshot.get('paths'): st.subheader('路由路径')
    for target,hops in (snapshot.get('paths') or {}).items():
        st.text(f"{target}  " + ' → '.join(h or '*' for h in hops))
    if snapshot.get('export_warning'):
        st.warning('静态拓扑图导出失败，实时逻辑拓扑仍可查看。')
        with st.expander('查看原始导出错误'): st.text(str(snapshot['export_warning']))

def discovery_status(online, total):
    ratio = online / total if total else 0
    pct = f'{ratio:.0%}' if total else '—'
    missing = total - online
    st.markdown(f'''<div style="background:#111d30;border:1px solid #26374e;border-radius:16px;padding:20px;display:flex;align-items:center;gap:24px;flex-wrap:wrap;min-height:240px">
    <div style="position:relative;width:160px;height:160px;flex-shrink:0;border-radius:50%;background:conic-gradient(#34d399 {ratio*360}deg,#f59e0b 0deg);{'background:#26374e;' if not total else ''}">
    <div style="position:absolute;inset:13px;background:#111d30;border-radius:50%;display:flex;flex-direction:column;align-items:center;justify-content:center"><strong style="font-size:32px;color:#f1f5f9">{pct}</strong><span style="font-size:12px;color:#94a3b8">本轮发现比例</span></div></div>
    <div style="flex:1;min-width:140px;font-size:15px;color:#cbd5e1">
    <div style="padding:12px 0;border-bottom:1px solid #26374e"><span style="color:#34d399">●</span> 本轮已发现 <strong style="float:right;color:#34d399">{online} 台</strong></div>
    <div style="padding:12px 0;border-bottom:1px solid #26374e"><span style="color:#f59e0b">●</span> 本轮未发现 <strong style="float:right;color:#f1f5f9">{missing} 台</strong></div>
    <div style="padding:12px 0">历史设备总数 <strong style="float:right;color:#f1f5f9">{total} 台</strong></div></div></div>''', unsafe_allow_html=True)
    st.caption('发现比例 = 本轮发现设备数 / 历史设备总数；不代表整个网段的发现覆盖率。')


def chart_panel(svg, columns, rows, height):
    """本地中文图表工具栏；不依赖外部脚本或网络资源。"""
    payload = json.dumps({'cols': columns, 'rows': rows}, ensure_ascii=False, default=str).replace('<', '\\u003c')
    template = r'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><style>
    *{box-sizing:border-box}body{margin:0;background:#111d30;color:#e2e8f0;font:14px system-ui,"Microsoft YaHei","PingFang SC","Noto Sans CJK SC",sans-serif}#chart{background:#111d30;padding:12px;border:1px solid #26374e;border-radius:12px}.tools{display:flex;flex-wrap:wrap;justify-content:flex-end;gap:8px;margin-bottom:8px}button{font:inherit;color:#e2e8f0;background:#17263a;border:1px solid #34465e;border-radius:7px;padding:7px 12px;cursor:pointer}button:hover{background:#24415b}svg{width:100%;height:auto;display:block;min-width:540px}#chart{overflow-x:auto}#chart:fullscreen{overflow:auto}#chart:fullscreen svg{max-height:85vh} .dialog{position:fixed;inset:0;z-index:10;background:#0009;display:grid;place-items:center}.dialog[hidden]{display:none}.panel{background:#17263a;border:1px solid #41536b;border-radius:12px;padding:18px;width:min(90%,800px);max-height:90%;overflow:auto}.panel h3{margin:0 0 12px}table{border-collapse:collapse;width:100%}td,th{text-align:left;padding:8px;border-bottom:1px solid #34465e}textarea{width:100%;min-height:100px;background:#111d30;color:#e2e8f0}#message{color:#a5d8f5;min-height:18px;font-size:12px}
    </style><section id="chart"><div class="tools"><button id="view">查看数据</button><button id="save">下载图表</button><button id="csv">下载数据</button><button id="copy">复制数据</button><button id="full">全屏查看</button></div>SVG<div id="message" role="status"></div><div class="dialog" id="dialog" hidden><section class="panel" role="dialog" aria-label="图表详情"><h3 id="title"></h3><div id="body"></div><button id="close">关闭</button></section></div></section><script>
    const data=PAYLOAD;const $=id=>document.getElementById(id);function el(t,v){let e=document.createElement(t);e.textContent=v;return e}function message(t){$('message').textContent=t}function csv(){return [data.cols,...data.rows].map(r=>r.map(v=>'"'+String(v??'').replaceAll('"','""')+'"').join(',')).join('\r\n')}function download(text,name,type){let a=document.createElement('a');a.href=URL.createObjectURL(new Blob([text],{type}));a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)}function dialog(title){$('title').textContent=title;$('body').replaceChildren();$('dialog').hidden=false;return $('body')}$('close').onclick=()=>$('dialog').hidden=true;document.addEventListener('keydown',e=>{if(e.key==='Escape')$('dialog').hidden=true});$('view').onclick=()=>{let b=dialog('图表数据'),t=document.createElement('table'),h=document.createElement('tr');data.cols.forEach(c=>h.append(el('th',c)));t.append(h);data.rows.forEach(r=>{let tr=document.createElement('tr');r.forEach(v=>tr.append(el('td',v??'未测量')));t.append(tr)});b.append(t)};$('save').onclick=()=>download(new XMLSerializer().serializeToString(document.querySelector('svg')),'性能图表.svg','image/svg+xml;charset=utf-8');$('csv').onclick=()=>download('\ufeff'+csv(),'性能数据.csv','text/csv;charset=utf-8');$('copy').onclick=async()=>{try{await navigator.clipboard.writeText(csv());message('数据已复制')}catch(e){let b=dialog('复制数据'),a=document.createElement('textarea');a.value=csv();b.append(el('p','请选中以下数据并复制。'),a);a.focus();a.select()}};$('full').onclick=async()=>{try{if(document.fullscreenElement){await document.exitFullscreen()}else{await $('chart').requestFullscreen()}}catch(e){message('当前浏览器不允许嵌入式全屏，可下载图表后查看。')}};document.addEventListener('fullscreenchange',()=>{$('full').textContent=document.fullscreenElement?'退出全屏':'全屏查看'});
    </script></html>'''
    html(template.replace('SVG', svg, 1).replace('PAYLOAD', payload, 1), height=height, scrolling=True)


def svg_text(x, y, value, size=14, anchor='middle', color='#cbd5e1', extra=''):
    return f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{color}" {extra}>{escape(str(value))}</text>'


def svg_wrap(width, height, content):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" font-family="system-ui, sans-serif" role="img" aria-label="网络性能图表"><rect width="100%" height="100%" fill="#111d30"/>{"".join(content)}</svg>'


def metric_bars(df, metric):
    valid = sort_ips(df.dropna(subset=[metric]).copy())
    if valid.empty:
        st.info('暂无有效测量。'); return
    label = METRICS[metric]
    width, left, right, top = 1000, 200, 90, 24
    step = 34; bottom = top + step*len(valid); height = bottom + 78
    upper = max(float(valid[metric].max())*1.23, 0.01); span=width-left-right
    parts=[]; rows=[]
    for i in range(6):
        x=left+span*i/5
        parts.append(f'<line x1="{x}" y1="{top}" x2="{x}" y2="{bottom}" stroke="#29394f"/>')
        parts.append(svg_text(x,bottom+23,f'{upper*i/5:.3g}',14))
    for j,(_,r) in enumerate(valid.iterrows()):
        value=float(r[metric]); ip=str(r['ip']); y=top+step*j+step/2; w=max(0,span*value/upper)
        parts.append(svg_text(left-12,y+5,ip,15,'end'))
        parts.append(f'<rect x="{left}" y="{y-9}" width="{w}" height="18" rx="4" fill="#38bdf8"><title>设备地址：{escape(ip)}　{escape(label)}：{value:.3f}</title></rect>')
        parts.append(svg_text(left+w+8,y+5,f'{value:.3f}',14,'start','#e2e8f0'))
        rows.append([ip,value])
    parts.append(svg_text((left+width-right)/2,bottom+54,label,16,color='#e2e8f0'))
    parts.append(svg_text(22,(top+bottom)/2,'设备地址',16,extra=f'transform="rotate(-90 22 {(top+bottom)/2})"'))
    chart_panel(svg_wrap(width,height,parts),['设备地址',label],rows,min(1200,max(350,height+95)))


def history_chart(series, metric):
    label=METRICS[metric]; valid=series.dropna(subset=['timestamp',metric]).copy()
    if valid.empty: st.info('暂无有效测量。'); return
    width,height=1000,340; left,right,top,bottom=100,30,24,260
    span=width-left-right; t0=valid['timestamp'].min(); t1=valid['timestamp'].max(); duration=(t1-t0).total_seconds()
    upper=max(float(valid[metric].max())*1.15,0.01); parts=[]; rows=[]; segment=[]
    for i in range(6):
        y=bottom-(bottom-top)*i/5
        parts.append(f'<line x1="{left}" y1="{y}" x2="{width-right}" y2="{y}" stroke="#29394f"/>')
        parts.append(svg_text(left-10,y+5,f'{upper*i/5:.3g}',14,'end'))
    for i in range(5 if duration else 1):
        frac=i/4 if duration else .5; x=left+span*frac
        t=t0+pd.Timedelta(seconds=duration*frac)
        parts.append(svg_text(x,bottom+24,t.strftime('%m-%d %H:%M:%S'),12))
    def flush():
        if len(segment)>1: parts.append(f'<polyline points="{" ".join(f"{x},{y}" for x,y in segment)}" fill="none" stroke="#38bdf8" stroke-width="2.5"/>')
        segment.clear()
    points=[]
    for _,r in series.iterrows():
        t=r['timestamp']; v=r[metric]
        if pd.isna(t): flush(); continue
        rows.append([t.strftime('%Y-%m-%d %H:%M:%S'),None if pd.isna(v) else float(v)])
        if pd.isna(v): flush(); continue
        x=left+span*((t-t0).total_seconds()/duration if duration else .5); y=bottom-(bottom-top)*float(v)/upper
        segment.append((x,y)); points.append(f'<circle cx="{x}" cy="{y}" r="4" fill="#38bdf8"><title>时间：{t.strftime("%Y-%m-%d %H:%M:%S")}　{escape(label)}：{float(v):.3f}</title></circle>')
    flush(); parts.extend(points)
    parts.append(svg_text((left+width-right)/2,bottom+55,'时间（北京时间）',16,color='#e2e8f0'))
    parts.append(svg_text(24,(top+bottom)/2,label,15,extra=f'transform="rotate(-90 24 {(top+bottom)/2})"'))
    chart_panel(svg_wrap(width,height,parts),['时间（北京时间）',label],rows,height+105)


@st.fragment(run_every='10s')
def show_live():
    status=load_json('status.json'); snapshot=load_json('snapshot.json')
    if status and status.get('error'):
        st.warning('最近一轮采集或导出失败，以下为最后成功快照。'); 
        with st.expander('查看原始错误详情'):
            st.text(str(status['error']))
    if not snapshot:
        st.info('等待首轮采集完成，请先启动采集程序。'); return
    run=snapshot['run']
    age=max(0,int((datetime.now(timezone.utc)-datetime.fromisoformat(run['timestamp'])).total_seconds()))
    age_text=f'{age} 秒前' if age<60 else f'{age//60} 分钟前' if age<3600 else f'{age//3600} 小时前' if age<86400 else f'{age//86400} 天前'
    meta = [('监控网络接口', run['interface']), ('监控网段', run['subnet']), ('当前采集轮次', f"第 {run['id']} 轮"), ('数据更新时间', age_text)]
    meta_html = ''.join(f'<div><span>{escape(k)}</span><b>{escape(str(v))}</b></div>' for k,v in meta)
    st.markdown(f'''<div class="ns-hero"><div class="ns-kicker">局域网实时监控</div><div class="ns-title">{escape(page)}</div><div class="ns-meta">{meta_html}</div></div>''',unsafe_allow_html=True)
    devices=sort_ips(frame(snapshot.get('devices',[]),['ip','mac','name','role','status','last_seen']))
    metrics=frame(snapshot.get('samples',[]),['run_id','ip','timestamp','icmp',*METRICS])
    for k in METRICS: metrics[k]=pd.to_numeric(metrics[k],errors='coerce')
    latest=sort_ips(metrics[metrics['run_id']==run['id']].copy())
    alerts=snapshot.get('alerts',[])
    online=int(devices['status'].eq('online').sum())
    if page=='系统概览':
        cols=st.columns(4)
        for c,label,value in zip(cols,['本轮发现设备','历史设备总数','本轮告警数量','当前采集轮次'],[online,len(devices),len(alerts),run['id']]): c.metric(label,value)
        left,right=st.columns([1,1])
        with left:
            st.subheader('设备发现状态')
            discovery_status(online, len(devices))
        with right:
            st.subheader('本轮性能概览')
            st.metric('平均往返时延（有效样本）',fmt(latest['rtt_ms'].mean())+' 毫秒' if latest['rtt_ms'].notna().any() else '未测量')
            st.metric('平均丢包率（有效样本）',fmt(latest['loss_pct'].mean(),2)+'%' if latest['loss_pct'].notna().any() else '未测量')
        st.subheader('本轮设备往返时延对比')
        if latest['rtt_ms'].notna().any(): metric_bars(latest, 'rtt_ms')
        else: st.info('暂无往返时延数据。')
    elif page=='设备列表':
        a,b=st.columns([2,1]); query=a.text_input('搜索设备（网络地址 / 硬件地址 / 名称）'); state=b.selectbox('发现状态',['全部',*STATES.values()],placeholder='请选择状态')
        display=devices.copy(); display['status']=display['status'].map(STATES).fillna('未知')
        display['role']=display['role'].map(role_label)
        display['last_seen']=beijing_time(display['last_seen']).fillna('未知')
        if query: display=display[display.fillna('').astype(str).apply(lambda s:s.str.contains(query,case=False,regex=False)).any(axis=1)]
        if state!='全部': display=display[display['status']==state]
        st.caption(f'显示 {len(display)} / {len(devices)} 台设备')
        for k in ['mac','name','role']: display[k]=display[k].fillna('未知')
        table(display.rename(columns={'ip':'设备地址','mac':'硬件地址','name':'设备名称','role':'角色','status':'发现状态','last_seen':'最近发现（北京时间）'}))
    elif page=='网络拓扑': show_topology(snapshot,run)
    elif page=='性能监测':
        st.subheader('本轮测量结果')
        display=latest[['ip',*METRICS,'icmp']].copy(); display['icmp']=display['icmp'].map(ICMP).fillna('未知')
        table(display.rename(columns={'ip':'设备地址',**METRICS,'icmp':'控制报文应答状态'}))
        metric=st.selectbox('对比指标',list(METRICS),format_func=METRICS.get,placeholder='请选择指标')
        valid=latest.dropna(subset=[metric])
        if not valid.empty: metric_bars(valid, metric)
        else: st.info('该指标暂无有效测量。')
    elif page=='历史分析':
        st.subheader('最近 60 轮性能趋势')
        if not metrics.empty:
            a,b=st.columns(2); target=a.selectbox('选择设备',sorted(metrics['ip'].dropna().unique(),key=ipkey),placeholder='请选择设备'); metric=b.selectbox('选择指标',list(METRICS),format_func=METRICS.get,placeholder='请选择指标')
            series=metrics[metrics['ip']==target][['timestamp',metric]].copy(); series['timestamp']=pd.to_datetime(series['timestamp'],utc=True,errors='coerce').dt.tz_convert('Asia/Shanghai').dt.tz_localize(None)
            if series[metric].notna().any(): history_chart(series.sort_values('timestamp'),metric)
            else: st.info('该设备暂无此指标的有效数据。')
        st.subheader('历史汇总')
        st.caption('汇总包括全部历史采集轮次；健康评分仅依据控制报文探测结果。')
        summary=sort_ips(frame(snapshot.get('summary',[]),list(SUMMARY)))
        table(summary.rename(columns=SUMMARY))
    elif page=='告警中心':
        st.metric('本轮告警数量',len(alerts))
        if alerts:
            st.warning('本轮存在告警，请查看详情。')
            display=sort_ips(frame(alerts,['ip','code','message']))
            display['message']=display['code'].map(ALERT_MESSAGES).fillna(display['message']).fillna('未知告警')
            display['code']=display['code'].map(ALERT_TYPES).fillna('其他告警')
            table(display.rename(columns={'ip':'设备地址','code':'告警类型','message':'告警详情'}))
        else: st.success('本轮没有告警。')
        

show_live()
