"""Parte matemática do projeto: lote econômico de compra com derivadas (SymPy).

Rode `python otimizacao.py` para reproduzir o exemplo no terminal.
"""
import math

import sympy as sp

# Q = unidades por pedido, D = demanda anual,
# S = custo de cada pedido, H = custo de guardar 1 unidade por 1 ano
Q, D, S, H = sp.symbols("Q D S H", positive=True)

# Função objetivo: custo anual = custo dos pedidos + custo de estocagem
C = S * D / Q + H * Q / 2

# Derivadas e ponto crítico
C1 = sp.diff(C, Q)              # 1ª derivada
C2 = sp.diff(C, Q, 2)           # 2ª derivada
Q_CRITICO = sp.solve(C1, Q)[0]  # onde C'(Q) = 0 (Q é positivo)


def custo(q, d, s, h):
    """Custo anual para pedidos de q unidades."""
    return float(C.subs({Q: q, D: d, S: s, H: h}))


def br(valor):
    """Número no formato brasileiro: 1.234,56"""
    return f"{valor:,.2f}".replace(",", "x").replace(".", ",").replace("x", ".")


def resolver(d, s, h, capacidade=None, compra_atual=None):
    """Calcula o pedido ótimo e devolve um dicionário com tudo que a tela mostra."""
    valores = {D: d, S: s, H: h}
    q_critico = float(Q_CRITICO.subs(valores))

    # Domínio: 1 <= Q <= capacidade (se houver)
    maximo = math.floor(capacidade) if capacidade else None

    # Como C''(Q) > 0, a função é convexa. Se o ponto crítico sair do domínio,
    # o mínimo fica na borda mais próxima dele.
    q_continuo = max(q_critico, 1)
    if maximo:
        q_continuo = min(q_continuo, maximo)

    # Só dá para comprar unidades inteiras: testamos o inteiro de baixo e o de cima
    candidatos = [math.floor(q_continuo), math.ceil(q_continuo)]
    q_otimo = min(candidatos, key=lambda q: custo(q, d, s, h))
    custo_otimo = custo(q_otimo, d, s, h)

    resultado = {
        "q_critico": q_critico,
        "q_otimo": q_otimo,
        "custo_otimo": custo_otimo,
        "custo_pedidos": s * d / q_otimo,
        "custo_estoque": h * q_otimo / 2,
        "pedidos_por_ano": d / q_otimo,
        "dias_entre_pedidos": 365 * q_otimo / d,
        "limitado_pela_capacidade": bool(maximo and q_critico > maximo),
        "custo_atual": None,
        "economia": None,
    }

    if compra_atual:
        resultado["custo_atual"] = custo(compra_atual, d, s, h)
        resultado["economia"] = resultado["custo_atual"] - custo_otimo

    # Sensibilidade 1: e se o comerciante pedir mais ou menos que o ótimo?
    resultado["sensibilidade_pedido"] = []
    for fator in (0.5, 0.8, 1.0, 1.2, 2.0):
        q = max(q_otimo * fator, 1)
        c = custo(q, d, s, h)
        resultado["sensibilidade_pedido"].append(
            {"variacao": round((fator - 1) * 100), "q": q, "custo": c,
             "aumento": (c / custo_otimo - 1) * 100})

    # Sensibilidade 2: e se os dados estiverem 20% errados?
    resultado["sensibilidade_dados"] = []
    for nome, simbolo in (("Demanda", D), ("Custo por pedido", S), ("Custo de estocagem", H)):
        linha = {"dado": nome}
        for chave, fator in (("menos20", 0.8), ("mais20", 1.2)):
            alterado = dict(valores)
            alterado[simbolo] = valores[simbolo] * fator
            linha[chave] = float(Q_CRITICO.subs(alterado))
        resultado["sensibilidade_dados"].append(linha)

    # Pontos do gráfico
    inicio = max(min(q_otimo, compra_atual or q_otimo) * 0.4, 1)
    fim = max(q_critico, q_otimo, compra_atual or 0) * 2
    passo = (fim - inicio) / 60
    resultado["grafico"] = []
    for i in range(61):
        q = inicio + i * passo
        resultado["grafico"].append(
            {"q": q, "pedidos": s * d / q, "estoque": h * q / 2, "custo": custo(q, d, s, h)})

    # Textos da seção "Como a solução foi escolhida"
    passos = [
        f"Função objetivo: C(Q) = ({br(s)} × {br(d)}) / Q + ({br(h)} × Q) / 2",
        f"Domínio: 1 ≤ Q" + (f" ≤ {maximo} (capacidade)" if maximo else " (sem limite de capacidade)"),
        f"1ª derivada: C'(Q) = −{br(s * d)} / Q² + {br(h / 2)}",
        f"Ponto crítico: C'(Q) = 0 → Q = √(2·D·S/H) = {br(q_critico)}",
        f"2ª derivada: C''(Q) = {br(2 * s * d)} / Q³ > 0, então a curva é convexa e o ponto é de mínimo.",
    ]
    # Análise de fronteira: custo nas bordas do domínio
    borda = f"Fronteira: C(1) = R$ {br(custo(1, d, s, h))}"
    if maximo:
        borda += f" e C({maximo}) = R$ {br(custo(maximo, d, s, h))}."
    else:
        borda += "; sem capacidade, o custo cresce sem limite quando Q aumenta."
    passos.append(borda)
    if resultado["limitado_pela_capacidade"]:
        passos.append(f"O ponto crítico passa da capacidade ({maximo}). Como o custo só "
                      "diminui até o ponto crítico, o melhor é pedir o máximo que cabe.")
    elif q_critico < 1:
        passos.append("O ponto crítico é menor que 1, então o melhor é Q = 1.")
    else:
        passos.append("Como não se compra fração de unidade, comparamos os inteiros "
                      "vizinhos e ficamos com o de menor custo.")
    passos.append(f"Recomendação: Q = {q_otimo}, com custo anual de R$ {br(custo_otimo)}.")
    resultado["passos"] = passos
    return resultado


if __name__ == "__main__":
    print("C(Q)   =", C)
    print("C'(Q)  =", C1)
    print("C''(Q) =", C2)
    print("Q*     =", Q_CRITICO)
    print()
    # D vem do artigo (49,2 x 12). S e H são valores supostos.
    for passo in resolver(590.4, 8, 2)["passos"]:
        print(passo)
