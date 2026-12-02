"""
Núcleo de cálculo dos sistemas de amortização.

Cada sistema é uma função independente (sac, price, sam, americano, alemao,
pagamentos_variaveis) que recebe:
    valor -> Decimal  (valor da dívida)
    i     -> Decimal  (taxa ao mês em fração, ex.: 0.02 = 2% a.m.)
    n     -> int      (prazo em meses inteiros)
e devolve um objeto `Resultado` com a tabela completa.

Precisão: todo o cálculo usa `decimal.Decimal` (nunca float). Cada valor da
tabela é arredondado ao centavo e o saldo devedor é atualizado com os valores
JÁ arredondados; na última parcela a amortização é igual ao saldo restante.
Assim a soma das amortizações é sempre exatamente o valor da dívida e o saldo
final é exatamente R$ 0,00 (sem resíduo de arredondamento).
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, getcontext

getcontext().prec = 60

CENTAVO = Decimal("0.01")
ZERO = Decimal(0)
MAX_MESES = 600
MAX_VALOR = Decimal(10) ** 12
MAX_TAXA_PCT = Decimal(1000)


class ErroDeEntrada(ValueError):
    """Dado informado pelo usuário é inválido."""


# --------------------------------------------------------------------------
# Estruturas e utilitários
# --------------------------------------------------------------------------
@dataclass
class Linha:
    periodo: int
    juros: Decimal
    amortizacao: Decimal
    parcela: Decimal
    saldo: Decimal


@dataclass
class Resultado:
    nome: str
    descricao: str
    linhas: list[Linha]
    total_pago: Decimal
    total_juros: Decimal
    saldo_final: Decimal
    periodo_quitacao: int | None  # None = dívida não quitada no prazo


def arredondar(x: Decimal) -> Decimal:
    return x.quantize(CENTAVO, rounding=ROUND_HALF_UP)


def _montar(nome: str, descricao: str, linhas: list[Linha]) -> Resultado:
    quitacao = next((l.periodo for l in linhas if l.periodo > 0 and l.saldo == 0), None)
    return Resultado(
        nome=nome,
        descricao=descricao,
        linhas=linhas,
        total_pago=sum((l.parcela for l in linhas), ZERO),
        total_juros=sum((l.juros for l in linhas), ZERO),
        saldo_final=linhas[-1].saldo,
        periodo_quitacao=quitacao,
    )


def _pmt_price(valor: Decimal, i: Decimal, n: int) -> Decimal:
    """Prestação constante (exata, sem arredondar)."""
    if i == 0:
        return valor / n
    return valor * i / (1 - (1 + i) ** -n)


def _por_amortizacoes(valor, i, amortizacoes, quitar_no_fim=True) -> list[Linha]:
    """Monta a tabela a partir de uma lista de amortizações por período.

    Juros = saldo anterior x i. Com `quitar_no_fim`, a última amortização é
    ajustada para zerar o saldo (absorve as diferenças de centavos).
    """
    saldo = valor
    linhas = [Linha(0, ZERO, ZERO, ZERO, valor)]
    n = len(amortizacoes)
    for k, a in enumerate(amortizacoes, start=1):
        juros = arredondar(saldo * i)
        if quitar_no_fim and k == n:
            am = saldo
        else:
            am = min(arredondar(a), saldo)
        saldo -= am
        linhas.append(Linha(k, juros, am, juros + am, saldo))
        if saldo == 0:  # quitada: não há mais o que pagar
            break
    return linhas


# --------------------------------------------------------------------------
# Validação de entrada
# --------------------------------------------------------------------------
def ler_decimal(texto, campo: str) -> Decimal:
    bruto = str(texto).strip().replace(" ", "")
    if not bruto:
        raise ErroDeEntrada(f"Informe {campo}.")
    if "," in bruto:  # formato brasileiro: 1.500,50
        bruto = bruto.replace(".", "").replace(",", ".")
    try:
        v = Decimal(bruto)
    except InvalidOperation:
        raise ErroDeEntrada(f"{campo[0].upper() + campo[1:]} inválido: use apenas números.") from None
    if not v.is_finite():
        raise ErroDeEntrada(f"{campo[0].upper() + campo[1:]} inválido.")
    return v


def validar_dados(valor, taxa_pct, meses) -> tuple[Decimal, Decimal, int]:
    """Valida os dados básicos. Devolve (valor, taxa mensal em fração, meses)."""
    v = ler_decimal(valor, "o valor da dívida")
    if v < 0:
        raise ErroDeEntrada("O valor da dívida não pode ser negativo.")
    v = arredondar(v)
    if v < CENTAVO:
        raise ErroDeEntrada("O valor da dívida deve ser de pelo menos R$ 0,01.")
    if v > MAX_VALOR:
        raise ErroDeEntrada("O valor da dívida é grande demais.")

    t = ler_decimal(taxa_pct, "a taxa de juros")
    if t < 0:
        raise ErroDeEntrada("A taxa de juros não pode ser negativa.")
    if t > MAX_TAXA_PCT:
        raise ErroDeEntrada(f"A taxa de juros mensal não pode passar de {MAX_TAXA_PCT}%.")

    m = ler_decimal(meses, "o prazo")
    if m < 0:
        raise ErroDeEntrada("O prazo não pode ser negativo.")
    if m != m.to_integral_value():
        raise ErroDeEntrada("O prazo deve ser em meses inteiros.")
    if m < 1:
        raise ErroDeEntrada("O prazo deve ser de pelo menos 1 mês.")
    if m > MAX_MESES:
        raise ErroDeEntrada(f"O prazo máximo é de {MAX_MESES} meses.")
    return v, t / 100, int(m)


# --------------------------------------------------------------------------
# Sistemas de amortização (uma função independente para cada)
# --------------------------------------------------------------------------
def sac(valor: Decimal, i: Decimal, n: int) -> Resultado:
    """SAC: amortização constante (valor/n); parcelas e juros decrescentes."""
    amorts = [valor / n] * n
    return _montar("SAC", "Sistema de Amortização Constante: a amortização é igual em todos os "
                   "meses; os juros e as parcelas diminuem.", _por_amortizacoes(valor, i, amorts))


def price(valor: Decimal, i: Decimal, n: int) -> Resultado:
    """Price (Francês): parcelas constantes; amortização crescente."""
    pmt = arredondar(_pmt_price(valor, i, n))
    saldo = valor
    linhas = [Linha(0, ZERO, ZERO, ZERO, valor)]
    for k in range(1, n + 1):
        juros = arredondar(saldo * i)
        if k == n:
            am = saldo
        else:
            am = min(max(pmt - juros, ZERO), saldo)
        saldo -= am
        linhas.append(Linha(k, juros, am, juros + am, saldo))
        if saldo == 0:
            break
    return _montar("Price", "Tabela Price: parcelas iguais; os juros diminuem e a amortização "
                   "aumenta a cada mês.", linhas)


def sam(valor: Decimal, i: Decimal, n: int) -> Resultado:
    """SAM (Misto): média aritmética entre SAC e Price (parcela, amortização e saldo)."""
    pmt = _pmt_price(valor, i, n)
    a1_price = pmt - valor * i
    amorts = []
    for k in range(1, n + 1):
        a_price = a1_price * (1 + i) ** (k - 1)
        amorts.append((valor / n + a_price) / 2)
    return _montar("SAM", "Sistema de Amortização Misto: cada parcela é a média entre a parcela "
                   "do SAC e a do Price.", _por_amortizacoes(valor, i, amorts))


def americano(valor: Decimal, i: Decimal, n: int) -> Resultado:
    """Americano: paga só os juros a cada mês; o principal é pago de uma vez no fim."""
    amorts = [ZERO] * (n - 1) + [valor]
    return _montar("Americano", "Sistema Americano: só os juros são pagos mensalmente; a dívida "
                   "inteira é amortizada na última parcela.", _por_amortizacoes(valor, i, amorts))


def alemao(valor: Decimal, i: Decimal, n: int) -> Resultado:
    """Alemão: prestações constantes com juros pagos ANTECIPADAMENTE.

    Juros antecipados usam a taxa d = i / (1 + i) sobre o saldo que restará após
    a amortização do mês. Na liberação do crédito (período 0) já se paga o juro
    do 1º mês e a última prestação não tem juros.
        R = PMT_price / (1 + i)        A_k = (1 + i) R - i S_(k-1)
    """
    d = i / (1 + i)
    r = arredondar(_pmt_price(valor, i, n) / (1 + i))
    saldo = valor
    j0 = arredondar(valor * d)
    linhas = [Linha(0, j0, ZERO, j0, valor)]
    for k in range(1, n + 1):
        if k == n:
            am, juros = saldo, ZERO
        else:
            am = arredondar((1 + i) * r - i * saldo)
            am = min(max(am, ZERO), saldo)
            juros = r - am
            if juros < 0:
                juros = ZERO
        saldo -= am
        linhas.append(Linha(k, juros, am, am + juros, saldo))
        if saldo == 0:
            break
    return _montar("Alemão", "Sistema Alemão: prestações iguais com juros pagos antecipadamente "
                   "(o período 0 é o juro cobrado na liberação do crédito).", linhas)


def pagamentos_variaveis(valor: Decimal, i: Decimal, n: int, amortizacoes_txt: list[str]) -> Resultado:
    """Pagamentos variáveis: o usuário informa a amortização de cada mês."""
    if len(amortizacoes_txt) != n:
        raise ErroDeEntrada(f"Informe a amortização dos {n} meses.")
    saldo, amorts = valor, []
    for k, txt in enumerate(amortizacoes_txt, start=1):
        a = ler_decimal(txt, f"a amortização do mês {k}")
        if a < 0:
            raise ErroDeEntrada(f"A amortização do mês {k} não pode ser negativa.")
        a = arredondar(a)
        if a > saldo:
            raise ErroDeEntrada(f"A amortização do mês {k} (R$ {a}) é maior que o saldo devedor "
                                f"(R$ {saldo}).")
        saldo -= a
        amorts.append(a)
    linhas = _por_amortizacoes(valor, i, amorts, quitar_no_fim=False)
    return _montar("Pagamentos variáveis", "Amortizações definidas por você para cada mês; "
                   "juros calculados sobre o saldo devedor.", linhas)


def calcular_todos(valor: Decimal, i: Decimal, n: int) -> list[Resultado]:
    return [sac(valor, i, n), price(valor, i, n), sam(valor, i, n), americano(valor, i, n),
            alemao(valor, i, n)]
