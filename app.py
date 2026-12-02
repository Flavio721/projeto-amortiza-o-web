"""
Simulador de Amortização — interface web (somente biblioteca padrão do Python).

Execute:  python app.py     (abre http://127.0.0.1:8000 no navegador)
"""
from __future__ import annotations

import html
import json
import os
import threading
import webbrowser
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

import amortizacao as am

CSS = """
:root{--bg:#f6f7f9;--card:#fff;--ink:#16202e;--mut:#5b6677;--line:#dde2ea;--acc:#1d4e89;--acc2:#e8f0fa;
--ok:#e6f4ea;--okink:#1b6b36;--err:#fdecec;--errink:#9b1c1c}
@media (prefers-color-scheme:dark){:root{--bg:#10151c;--card:#171e28;--ink:#e6ebf2;--mut:#98a3b3;--line:#2a3442;
--acc:#7db1ee;--acc2:#1c2b40;--ok:#173324;--okink:#7fd69b;--err:#3a1a1a;--errink:#ff9d9d}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);
font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:1040px;margin:0 auto;padding:28px 16px 64px}
h1{font-size:1.7rem;margin:0 0 4px;letter-spacing:-.01em}h2{font-size:1.2rem;margin:0 0 4px}
.sub{color:var(--mut);margin:0 0 22px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:20px;margin-bottom:22px}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}
@media(max-width:700px){.grid{grid-template-columns:1fr}}
label{display:block;font-weight:600;font-size:.92rem}
input[type=text]{width:100%;margin-top:5px;padding:9px 10px;font:inherit;color:inherit;background:var(--bg);
border:1px solid var(--line);border-radius:6px}
input:focus-visible,button:focus-visible{outline:3px solid var(--acc);outline-offset:1px}
.hint{font-weight:400;color:var(--mut);font-size:.82rem}
fieldset{border:0;padding:0;margin:18px 0 0}legend{font-weight:600;font-size:.92rem;margin-bottom:6px}
.radios label{display:inline-flex;gap:6px;align-items:center;font-weight:400;margin-right:18px}
#amorts{display:grid;grid-template-columns:repeat(auto-fill,minmax(130px,1fr));gap:10px;margin-top:12px}
#amorts label{font-weight:500;font-size:.82rem}
button{font:inherit;font-weight:600;border-radius:6px;padding:10px 18px;cursor:pointer;border:1px solid var(--acc);
background:var(--acc);color:#fff}button.sec{background:transparent;color:var(--acc)}
.acoes{display:flex;gap:10px;margin-top:20px;flex-wrap:wrap}
.erro{background:var(--err);color:var(--errink);border-radius:8px;padding:12px 14px;margin-bottom:18px;font-weight:600}
.aviso{background:var(--acc2);border-radius:8px;padding:10px 14px;margin:10px 0}
.wrap{overflow-x:auto}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
th,td{padding:7px 12px;text-align:right;border-bottom:1px solid var(--line);white-space:nowrap}
th:first-child,td:first-child{text-align:left}thead th{background:var(--acc2);font-size:.85rem}
tbody tr:nth-child(even){background:color-mix(in srgb,var(--acc2) 35%,transparent)}
tr.quit td{background:var(--ok);font-weight:600}.sel{color:var(--okink);font-size:.78rem;margin-left:8px}
tfoot td{font-weight:700;border-top:2px solid var(--ink);border-bottom:0}
.desc{color:var(--mut);margin:0 0 12px}.res{break-inside:avoid}
@media print{body{background:#fff;color:#000}.noprint{display:none!important}.card{border:0;padding:0}
.res{page-break-inside:avoid;margin-bottom:28px}th,td{padding:3px 8px;font-size:11px}}
"""

JS = """
const $=s=>document.querySelector(s);
function rebuild(){
  const sim=$('#var-sim').checked; $('#var-box').hidden=!sim; if(!sim)return;
  const box=$('#amorts'), n=parseInt($('#meses').value,10);
  const prev=[...box.querySelectorAll('input')].map(i=>i.value); box.innerHTML='';
  if(!(n>=1&&n<=600)){box.textContent='Informe um prazo válido (1 a 600 meses) para listar os meses.';return;}
  for(let k=1;k<=n;k++){const l=document.createElement('label');
    l.innerHTML='Mês '+k+'<input type="text" inputmode="decimal" name="amort_'+k+'">';
    l.querySelector('input').value=prev[k-1]??INIT[k-1]??''; box.appendChild(l);}
}
function igual(){
  let v=$('#valor').value.trim(); if(v.includes(','))v=v.replace(/\\./g,'').replace(',','.');
  v=parseFloat(v); const n=parseInt($('#meses').value,10); if(!(v>0&&n>0))return;
  const c=Math.floor(v*100/n), ins=[...$('#amorts').querySelectorAll('input')];
  ins.forEach((e,k)=>{e.value=((k===n-1?Math.round(v*100)-c*(n-1):c)/100).toFixed(2).replace('.',',')});
}
document.querySelectorAll('input[name=variavel]').forEach(e=>e.addEventListener('change',rebuild));
$('#meses').addEventListener('input',rebuild); $('#igual').addEventListener('click',igual); rebuild();
"""


def brl(v: Decimal) -> str:
    return f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def esc(x) -> str:
    return html.escape(str(x), quote=True)


def tabela(r: am.Resultado) -> str:
    corpo = []
    for l in r.linhas:
        quit_ = l.periodo > 0 and l.saldo == 0
        marca = '<span class="sel">quitada</span>' if quit_ else ""
        corpo.append(
            f'<tr{" class=quit" if quit_ else ""}><td>{l.periodo}{marca}</td><td>{brl(l.parcela)}</td>'
            f"<td>{brl(l.juros)}</td><td>{brl(l.amortizacao)}</td><td>{brl(l.saldo)}</td></tr>")
    soma_am = sum((l.amortizacao for l in r.linhas), Decimal(0))
    if r.periodo_quitacao:
        status = f"Dívida quitada no mês {r.periodo_quitacao}."
    else:
        status = f"Atenção: a dívida não foi quitada no prazo. Saldo devedor restante: R$ {brl(r.saldo_final)}."
    return f"""<section class="card res"><h2>{esc(r.nome)}</h2><p class="desc">{esc(r.descricao)}</p>
<div class="wrap"><table><thead><tr><th>Mês</th><th>Parcela (R$)</th><th>Juros (R$)</th>
<th>Amortização (R$)</th><th>Saldo devedor (R$)</th></tr></thead><tbody>{''.join(corpo)}</tbody>
<tfoot><tr><td>Total</td><td>{brl(r.total_pago)}</td><td>{brl(r.total_juros)}</td><td>{brl(soma_am)}</td><td></td></tr></tfoot>
</table></div><p class="aviso">{esc(status)}</p></section>"""


def comparativo(rs: list[am.Resultado]) -> str:
    linhas = "".join(
        f"<tr><td>{esc(r.nome)}</td><td>{brl(r.linhas[1].parcela)}</td><td>{brl(r.linhas[-1].parcela)}</td>"
        f"<td>{brl(r.total_juros)}</td><td>{brl(r.total_pago)}</td></tr>" for r in rs)
    return f"""<section class="card res"><h2>Comparativo</h2><div class="wrap"><table><thead><tr><th>Sistema</th>
<th>1ª parcela (R$)</th><th>Última parcela (R$)</th><th>Total de juros (R$)</th><th>Total pago (R$)</th></tr></thead>
<tbody>{linhas}</tbody></table></div></section>"""


def pagina(f: dict, resultados=None, erro: str | None = None, titulo_calc: str = "") -> str:
    var_sim = f.get("variavel") == "sim"
    init = [f.get(f"amort_{k}", "") for k in range(1, 601)]
    init_json = json.dumps(init).replace("<", "\\u003c")
    erro_html = f'<div class="erro" role="alert">{esc(erro)}</div>' if erro else ""
    res_html = ""
    if resultados:
        res_html = (f'<div class="noprint acoes" style="margin:0 0 18px"><button type="button" class="sec" '
                    f'onclick="window.print()">Salvar como PDF / imprimir</button></div>'
                    f"<h2 style='margin-bottom:14px'>{esc(titulo_calc)}</h2>"
                    + comparativo(resultados) + "".join(tabela(r) for r in resultados))
    return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Simulador de Amortização</title>
<style>{CSS}</style></head><body><main>
<header class="noprint"><h1>Simulador de amortização</h1>
<p class="sub">SAC, Price, SAM, Americano, Alemão e pagamentos variáveis, com tabelas mês a mês.</p></header>
<form method="post" action="/calcular" class="card noprint" autocomplete="off">{erro_html}
<div class="grid">
<label for="valor">Valor da dívida (R$)<input type="text" id="valor" name="valor" inputmode="decimal" required
 value="{esc(f.get('valor', ''))}" placeholder="10000,00"></label>
<label for="taxa">Taxa de juros (% ao mês)<input type="text" id="taxa" name="taxa" inputmode="decimal" required
 value="{esc(f.get('taxa', ''))}" placeholder="2,5"></label>
<label for="meses">Prazo (meses inteiros)<input type="text" id="meses" name="meses" inputmode="numeric" required
 value="{esc(f.get('meses', ''))}" placeholder="12"></label></div>
<p class="hint">Use vírgula para as casas decimais (ex.: 1.500,50).</p>
<fieldset class="radios"><legend>Calcular também o sistema de pagamentos variáveis?</legend>
<label><input type="radio" name="variavel" value="nao" {"" if var_sim else "checked"}> Não</label>
<label><input type="radio" id="var-sim" name="variavel" value="sim" {"checked" if var_sim else ""}> Sim</label></fieldset>
<div id="var-box" hidden><p class="hint">Informe quanto será amortizado (do principal) em cada mês.
Os juros são calculados sobre o saldo devedor.</p>
<button type="button" class="sec" id="igual">Preencher com valores iguais</button><div id="amorts"></div></div>
<div class="acoes"><button type="submit">Calcular</button></div></form>
{res_html}</main><script>const INIT={init_json};{JS}</script></body></html>"""


def processar(form: dict) -> str:
    try:
        valor, i, n = am.validar_dados(form.get("valor", ""), form.get("taxa", ""), form.get("meses", ""))
        resultados = []
        if form.get("variavel") == "sim":
            resultados.append(am.pagamentos_variaveis(
                valor, i, n, [form.get(f"amort_{k}", "") for k in range(1, n + 1)]))
        resultados += am.calcular_todos(valor, i, n)
    except am.ErroDeEntrada as e:
        return pagina(form, erro=str(e))
    titulo = (f"Dívida de R$ {brl(valor)} · {brl(i * 100)}% ao mês · {n} "
              f"{'mês' if n == 1 else 'meses'}")
    return pagina(form, resultados, titulo_calc=titulo)


class Handler(BaseHTTPRequestHandler):
    def _enviar(self, corpo: str, status=200):
        dados = corpo.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)

    def do_GET(self):
        caminho = self.path.split("?")[0]
        if caminho == "/":
            self._enviar(pagina({}))
        elif caminho == "/calcular":  # aberta direto no navegador: volta ao formulário
            self.send_response(303)
            self.send_header("Location", "/")
            self.send_header("Content-Length", "0")
            self.end_headers()
        else:
            self._enviar("<h1>404</h1>", 404)

    def do_POST(self):
        if self.path.split("?")[0] not in ("/calcular", "/calcular/"):
            return self._enviar("<h1>404</h1>", 404)
        tam = min(int(self.headers.get("Content-Length") or 0), 1_000_000)
        dados = parse_qs(self.rfile.read(tam).decode("utf-8", "replace"), keep_blank_values=True)
        self._enviar(processar({k: v[0] for k, v in dados.items()}))

    def log_message(self, *args):
        pass


def main():
    porta = int(os.environ.get("PORT", 8000))
    servidor = None
    for p in range(porta, porta + 20):
        try:
            servidor = ThreadingHTTPServer(("127.0.0.1", p), Handler)
            break
        except OSError:
            continue
    if servidor is None:
        raise SystemExit("Nenhuma porta livre encontrada.")
    url = f"http://127.0.0.1:{servidor.server_address[1]}"
    print(f"Simulador rodando em {url}  (Ctrl+C para encerrar)")
    threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nEncerrado.")


if __name__ == "__main__":
    main()