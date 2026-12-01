import csv
import io
import logging
import math
import os

from flask import Flask, Response, jsonify, render_template, request

import banco
from otimizacao import resolver

PASTA = os.path.dirname(os.path.abspath(__file__))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.StreamHandler(),
              logging.FileHandler(os.path.join(PASTA, "app.log"), encoding="utf-8")])

app = Flask(__name__)
app.config["BANCO"] = os.path.join(PASTA, "dados.db")
app.config["MAX_CONTENT_LENGTH"] = 1024 * 1024  # CSV de no máximo 1 MB


def ler_numero(dados, campo, nome, obrigatorio=True):
    """Converte para número (aceita vírgula) e valida."""
    texto = str(dados.get(campo) or "").strip().replace(",", ".")
    if not texto:
        if obrigatorio:
            raise ValueError(f"Preencha o campo: {nome}.")
        return None
    try:
        numero = float(texto)
    except ValueError:
        raise ValueError(f"{nome} precisa ser um número.")
    if not math.isfinite(numero) or numero <= 0 or numero > 1e9:
        raise ValueError(f"{nome} precisa ser maior que zero (e no máximo 1 bilhão).")
    return numero


def validar(dados):
    if not isinstance(dados, dict):
        raise ValueError("Dados inválidos.")
    produto = str(dados.get("produto") or "").strip()
    if not produto:
        raise ValueError("Informe o nome do produto.")
    limpos = {
        "produto": produto[:80],
        "demanda_anual": ler_numero(dados, "demanda_anual", "Demanda anual"),
        "custo_pedido": ler_numero(dados, "custo_pedido", "Custo por pedido"),
        "custo_estoque": ler_numero(dados, "custo_estoque", "Custo de estocagem"),
        "capacidade": ler_numero(dados, "capacidade", "Capacidade", obrigatorio=False),
        "compra_atual": ler_numero(dados, "compra_atual", "Compra atual", obrigatorio=False),
    }
    if limpos["capacidade"] and limpos["capacidade"] < 1:
        raise ValueError("A capacidade precisa ser de pelo menos 1 unidade.")
    return limpos


def calcular_dados(dados):
    return resolver(dados["demanda_anual"], dados["custo_pedido"], dados["custo_estoque"],
                    dados["capacidade"], dados["compra_atual"])


@app.get("/")
def inicio():
    return render_template("index.html")


@app.post("/api/calcular")
def calcular():
    try:
        dados = validar(request.get_json(silent=True))
    except ValueError as erro:
        logging.warning("Dados recusados: %s", erro)
        return jsonify(erro=str(erro)), 400
    resultado = calcular_dados(dados)
    banco.salvar(app.config["BANCO"], dados, resultado)
    logging.info("Calculado %s: Q=%s", dados["produto"], resultado["q_otimo"])
    return jsonify(resultado)


@app.post("/api/simular")
def simular():
    """Calcula sem salvar no histórico (usado na apresentação)."""
    try:
        dados = validar(request.get_json(silent=True))
    except ValueError as erro:
        return jsonify(erro=str(erro)), 400
    return jsonify(calcular_dados(dados))


@app.get("/api/mercadinho")
def mercadinho():
    """Dados coletados no mercadinho, já calculados."""
    try:
        with open(os.path.join(PASTA, "exemplos", "mercadinho.csv"), encoding="utf-8-sig") as arquivo:
            produtos = [validar(linha) for linha in csv.DictReader(arquivo, delimiter=";")]
    except (OSError, ValueError) as erro:
        logging.error("Falha ao ler os dados do mercadinho: %s", erro)
        return jsonify(erro="Não foi possível ler exemplos/mercadinho.csv."), 500
    return jsonify([{"dados": dados, "resultado": calcular_dados(dados)} for dados in produtos])


@app.get("/api/historico")
def historico():
    return jsonify(banco.listar(app.config["BANCO"]))


@app.delete("/api/historico/<int:id_calculo>")
def remover(id_calculo):
    if not banco.apagar(app.config["BANCO"], id_calculo):
        return jsonify(erro="Registro não encontrado."), 404
    logging.info("Registro %s apagado", id_calculo)
    return jsonify(ok=True)


@app.get("/api/exportar")
def exportar():
    """CSV com ; e vírgula decimal, para abrir direto no Excel em português."""
    colunas = banco.CAMPOS + ["q_otimo", "custo_otimo", "criado_em"]
    saida = io.StringIO()
    escritor = csv.writer(saida, delimiter=";")
    escritor.writerow(colunas)
    for linha in banco.listar(app.config["BANCO"]):
        escritor.writerow([str(linha[c]).replace(".", ",") if isinstance(linha[c], float)
                           else linha[c] for c in colunas])
    return Response("﻿" + saida.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=calculos.csv"})


@app.post("/api/importar")
def importar():
    arquivo = request.files.get("arquivo")
    if not arquivo:
        return jsonify(erro="Escolha um arquivo CSV."), 400
    try:
        texto = arquivo.read().decode("utf-8-sig")
        leitor = csv.DictReader(io.StringIO(texto), delimiter=";")
        faltando = [c for c in banco.CAMPOS[:4] if c not in (leitor.fieldnames or [])]
        if faltando:
            raise ValueError("Faltam colunas no CSV: " + ", ".join(faltando))
        # Primeiro valida tudo; só salva se nenhuma linha tiver erro
        validos = []
        for numero, linha in enumerate(leitor, start=2):
            try:
                validos.append(validar(linha))
            except ValueError as erro:
                raise ValueError(f"Linha {numero}: {erro}")
    except UnicodeDecodeError:
        return jsonify(erro="Salve o arquivo como CSV UTF-8."), 400
    except (ValueError, csv.Error) as erro:
        logging.warning("Importação recusada: %s", erro)
        return jsonify(erro=str(erro)), 400
    for dados in validos:
        banco.salvar(app.config["BANCO"], dados, calcular_dados(dados))
    logging.info("%s linhas importadas", len(validos))
    return jsonify(importados=len(validos))


banco.criar_tabela(app.config["BANCO"])

if __name__ == "__main__":
    app.run(port=5000)
