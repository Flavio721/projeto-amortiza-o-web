# Simulador de Amortização

Simulador de pagamento de dívidas em Python com interface web. Calcula e mostra, mês a mês, a evolução
da parcela, dos juros, da amortização e do saldo devedor nos sistemas **SAC, Price, SAM, Americano e Alemão**,
mais o sistema de **pagamentos variáveis** (opcional, com amortização informada pelo usuário).

Usa apenas a biblioteca padrão do Python (3.9+). Não precisa instalar nada.

## Como executar

```bash
python app.py
```

O navegador abre em `http://127.0.0.1:8000`. Preencha valor, taxa (% ao mês) e prazo (meses) e clique em
**Calcular**. Para fazer outro cálculo, basta alterar os campos e calcular de novo, sem reiniciar o programa.
O botão **Salvar como PDF / imprimir** gera o PDF das tabelas pelo próprio navegador.

## Estrutura

| Arquivo | Função |
|---|---|
| `amortizacao.py` | Cálculo: uma função independente por sistema (`sac`, `price`, `sam`, `americano`, `alemao`, `pagamentos_variaveis`) e validação dos dados |
| `app.py` | Servidor web e geração das páginas/tabelas |
| `test_amortizacao.py` | Testes automatizados (`python test_amortizacao.py`) |

## Regras e decisões de cálculo

- **Validação:** valor da dívida, taxa e prazo não aceitam valores negativos. Dívida e prazo precisam ser maiores
  que zero; a taxa pode ser 0%. O prazo deve ser um número inteiro de meses (1 a 600).
- **Precisão:** tudo é calculado com `decimal.Decimal` (sem `float`). Cada valor é arredondado ao centavo e o
  saldo é atualizado com os valores arredondados; a última amortização é igual ao saldo restante. Resultado:
  a soma das amortizações é exatamente a dívida e o saldo final é exatamente 0,00.
- **Quitação:** a linha em que o saldo chega a zero é destacada e marcada como "quitada". Nos pagamentos
  variáveis a quitação pode ocorrer antes do prazo (a tabela termina nela); se as amortizações não cobrirem a
  dívida, o programa avisa o saldo restante.
- **SAC:** amortização constante = valor / n.
- **Price:** parcela constante `PMT = PV·i / (1 − (1+i)^−n)`.
- **SAM:** parcela, amortização e saldo são a média aritmética entre SAC e Price.
- **Americano:** só juros durante o prazo; o principal é pago na última parcela.
- **Alemão:** prestações constantes com juros **antecipados** (taxa `d = i/(1+i)`). O período 0 é o juro cobrado
  na liberação do crédito; a última prestação não tem juros. `R = PMT_price / (1+i)`.
  Se o seu professor usa outra convenção para o Alemão, ajuste apenas a função `alemao` em `amortizacao.py`.
- **Pagamentos variáveis:** juros = saldo anterior × taxa; parcela = amortização informada + juros.

## Gerar um executável (opcional)

```bash
pip install pyinstaller
pyinstaller --onefile --name simulador-amortizacao app.py
```

O executável fica em `dist/`. Ao abri-lo, ele inicia o servidor local e abre o navegador.
