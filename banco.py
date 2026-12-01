"""Persistência dos dados em SQLite."""
import sqlite3
from contextlib import closing

CAMPOS = ["produto", "demanda_anual", "custo_pedido", "custo_estoque",
          "capacidade", "compra_atual"]


def conectar(caminho):
    conexao = sqlite3.connect(caminho)
    conexao.row_factory = sqlite3.Row
    return conexao


def criar_tabela(caminho):
    with closing(conectar(caminho)) as con, con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS calculos (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                produto       TEXT NOT NULL,
                demanda_anual REAL NOT NULL,
                custo_pedido  REAL NOT NULL,
                custo_estoque REAL NOT NULL,
                capacidade    REAL,
                compra_atual  REAL,
                q_otimo       INTEGER NOT NULL,
                custo_otimo   REAL NOT NULL,
                criado_em     TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            )""")


def salvar(caminho, dados, resultado):
    colunas = CAMPOS + ["q_otimo", "custo_otimo"]
    valores = [dados[c] for c in CAMPOS] + [resultado["q_otimo"], resultado["custo_otimo"]]
    marcas = ", ".join("?" for _ in colunas)
    with closing(conectar(caminho)) as con, con:
        con.execute(f"INSERT INTO calculos ({', '.join(colunas)}) VALUES ({marcas})", valores)


def listar(caminho):
    with closing(conectar(caminho)) as con:
        linhas = con.execute("SELECT * FROM calculos ORDER BY id DESC").fetchall()
    return [dict(linha) for linha in linhas]


def apagar(caminho, id_calculo):
    with closing(conectar(caminho)) as con, con:
        return con.execute("DELETE FROM calculos WHERE id = ?", (id_calculo,)).rowcount
