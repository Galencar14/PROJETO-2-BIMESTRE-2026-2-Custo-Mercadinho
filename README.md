# Compra Certa: lote econômico de compra

Sistema web que recomenda quantas unidades um mercadinho deve pedir por vez para
minimizar o custo anual de pedidos e estocagem, usando derivadas.
Projeto de Resolução Diferencial de Problemas (CESUPA, Prof. Pedro Girotto).

## Modelo
`C(Q) = S·D/Q + H·Q/2`, com `1 ≤ Q ≤ capacidade`.
`C'(Q) = 0` dá `Q* = √(2DS/H)`; como `C''(Q) = 2SD/Q³ > 0`, é um mínimo.

Hipóteses: demanda constante, sem desconto por volume, sem falta e sem perda por validade.

Artigo base: CARRIJO, J. C.; LONGHINI, T. M. Proposta de gestão e dimensionamento de
estoques em uma mercearia de pequeno porte. Vianna Sapiens, v. 11, n. 2, 2020.
DOI: 10.31994/rvs.v11i2.657.

## Requisitos
Python 3.10 ou superior. Bibliotecas: Flask e SymPy.

## Instalação e execução
```
python -m venv .venv
.venv\Scripts\activate        (Windows)
source .venv/bin/activate     (Linux/Mac)
pip install -r requirements.txt
python app.py
```
Abra http://127.0.0.1:5000

## Exemplo de uso
Café 500 g, demanda 590,4, custo por pedido 8, custo de estocagem 2.
Resultado: pedir 69 unidades (custo anual de R$ 137,45).
A demanda vem do artigo (49,2 × 12); os custos são **supostos**.

## Dados do mercadinho
O botão **Carregar dados do mercadinho** lê `exemplos/mercadinho.csv` (10 produtos coletados em
um comércio de bairro) sem gravar no histórico. Os valores são estimativas do comerciante e
incluem premissas (taxa de 13,75% a.a., valor da hora pelo salário mínimo e tempos de pedido).

Os gráficos usam Chart.js 4.4.1 (MIT), incluído em `static/`, e funcionam sem internet.

## Reproduzir os cálculos com SymPy
```
python otimizacao.py
```
Mostra a função, as derivadas, o ponto crítico e os passos do exemplo.

## Importar e exportar
- Exportar: link "Exportar CSV" na tela.
- Importar: campo "Importar CSV". Separador `;`, UTF-8, com as colunas
  `produto;demanda_anual;custo_pedido;custo_estoque;capacidade;compra_atual`
  (as duas últimas são opcionais). Veja `exemplos/produtos.csv`.
- A importação salva tudo ou nada: se uma linha tiver erro, nenhuma é gravada.

## Banco de dados (SQLite, `dados.db`, criado automaticamente)
Tabela `calculos`: `id`, `produto`, `demanda_anual`, `custo_pedido`, `custo_estoque`,
`capacidade`, `compra_atual`, `q_otimo`, `custo_otimo`, `criado_em`.

## API
| Método | Rota | Função |
|---|---|---|
| POST | /api/calcular | calcula e salva |
| POST | /api/simular | calcula sem salvar |
| GET | /api/mercadinho | dados coletados |
| GET | /api/historico | lista os cálculos |
| DELETE | /api/historico/<id> | apaga um cálculo |
| GET | /api/exportar | baixa o CSV |
| POST | /api/importar | envia um CSV |

Erros e operações ficam registrados em `app.log`.

## Arquivos
- `otimizacao.py`: matemática
- `app.py`: servidor e validação
- `banco.py`: SQLite
- `templates/` e `static/`: tela
- `test_app.py`: testes (`python -m unittest`)

## Licença
MIT (arquivo LICENSE).
