"""Render validated local windows using only numeric samples. No browser libraries or external resources."""
from itertools import accumulate


def plot(values, ends, budget):
    # Assign intervals by their end, leaving empty seconds blank when a long stall spans multiple buckets.
    peaks = [0] * ((ends[-1] + 999_999_999) // 1_000_000_000)
    for end, value in zip(ends, values):
        index = (end - 1) // 1_000_000_000
        peaks[index] = max(peaks[index], value / 1e6)
    width = 900 / len(peaks)
    scale = 120 / max(budget * 1.3, max(peaks))
    limit = 130 - budget * scale
    bars = []
    for i, ms in enumerate(peaks):
        h = ms * scale
        color = '#be4e2c' if ms > budget else '#08776f'
        bars.append(f'<rect x="{i*width:.2f}" y="{130-h:.2f}" width="{width*.88:.2f}" height="{h:.2f}" '
                    f'fill="{color}"><title>{i}–{i+1} 秒 · {ms:.2f} ms</title></rect>')
    return (f'<svg viewBox="0 0 900 135" role="img" aria-label="每秒最大值，虚线为参考预算">'
            + ''.join(bars) + f'<path d="M0 {limit:.2f}h900" stroke="#283d50" stroke-dasharray="5 4"/></svg>'
            f'<div class="axis"><span>0 s</span><span>虚线 {budget:.2f} ms</span><span>{len(peaks)} s</span></div>')


def panel(name, data, row):
    host = data['side'] == 'server'
    stats = row['work' if host else 'gaps']
    values = [a+b for a, b in zip(data['ticksNs'], data['tailsNs'])] if host else data['gapsNs']
    ends = list(accumulate(data['gapsNs']))
    if host:
        context = (f"{row['tps']:.2f} TPS · {data['minPlayers']}–{data['maxPlayers']} 人 · "
                   f"原版 P99 {row['mspt']['p99Ms']:.2f} ms · 刻末回调 P99 {row['endCallbacks']['p99Ms']:.2f} ms")
    else:
        context = f"{row['fps']:.2f} FPS · 采样起点相对服务器 {row['startOffsetMs']:+d} ms"
    alloc = row['mainBytesPerSample']
    allocation = '不可用' if alloc is None else f'{alloc/1024:.1f} KiB'
    items = [('P50', 'p50Ms'), ('P95', 'p95Ms'), ('P99', 'p99Ms'), ('最大', 'maxMs')]
    metrics = ''.join(f'<div>{label} · ms<b>{stats[key]:.2f}</b></div>' for label, key in items)
    top = sorted(range(len(values)), key=values.__getitem__, reverse=True)[:5]
    rows = ''.join(f'<tr><td>{i+1}</td><td>{ends[i]/1e9:.3f} s</td><td>{values[i]/1e6:.2f} ms</td>'
                   f'<td>{data["gapsNs"][i]/1e6:.2f} ms</td></tr>' for i in top)
    return f"""<section><h2>{name}</h2><p>{context}</p><div class="grid">{metrics}</div>
<p>{len(values)} 个样本 · 超过 50 ms 共 {stats['over50ms']} 次 · 至少 100 ms 共 {stats['atLeast100ms']} 次
· 主线程平均分配 {allocation} / 样本</p>
{plot(values, ends, 50 if host else 1000/60)}
<details><summary>查看最慢的 5 个样本</summary><table>
<tr><th>序号</th><th>相对结束时刻</th><th>指标值</th><th>相邻结束间隔</th></tr>{rows}</table></details></section>"""


def render(server, clients, result):
    # Limit visual output size independently of the collector's array limit.
    if any(sum(raw['gapsNs']) > 3600 * 10**9 for raw in [server, *clients]):
        raise ValueError('Window too long to plot')
    body = panel('服务端 · 每刻计算时间', server, result['server'])
    for i, (raw, stats) in enumerate(zip(clients, result['clients']), 1):
        body += panel(f'测试客户端 {i} · 世界帧间隔', raw, stats)
    return """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Appletrain 双端性能报告</title>
<style>body{font:16px/1.6 system-ui,sans-serif;color:#193449;background:#eef3f6;max-width:960px;margin:3% auto;padding:0 3%}
section{background:white;padding:3%;border-radius:12px;margin:1rem auto}h2{margin:0}p,.axis{color:#43596b;font-size:14px}
.grid,.axis{display:flex;justify-content:space-between;flex-wrap:wrap;gap:.6rem}
.grid div{flex:1;background:#edf6f5;padding:.7em 1em;border-radius:6px;white-space:nowrap}
b{display:block;font-size:1.45em}svg,table{width:100%}rect:hover{fill:#253e65}
summary{color:#075e57;cursor:pointer}details{margin-top:1em}td,th{text-align:right;border-bottom:1px solid #dfe6eb}
@media print{section{break-inside:avoid}}</style><main><h1>Appletrain 双端性能报告</h1>""" + f"""
<p>预热 {server['warmup']} s · 采样 {server['seconds']} s · 按各端计时。柱高为该秒结束的样本最大值，
橙色表示超出 20 TPS 或 60 FPS 参考预算。悬停查看读数。各图纵轴独立。</p>{body}
<p>每刻计算时间取同一刻的原版耗时加默认刻末回调。帧间隔包含限帧与调度。
主线程分配与堆净增长含义不同。跨机器比较前请核实时间偏移和人数。</p></main></html>"""
