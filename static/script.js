const form = document.getElementById("formulario");
const $ = (id) => document.getElementById(id);

const reais = (v) => v.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const numero = (v) => v.toLocaleString("pt-BR", { maximumFractionDigits: 1 });
const lerNumero = (texto) => parseFloat(String(texto ?? "").replace(",", ".")) || null;

const VERDE = "#146c4a", LARANJA = "#e8871e", AZUL = "#3578c6", CINZA = "#9aa8a0";
const graficos = {};   // guarda os gráficos para destruir antes de redesenhar
let atual = null;      // resultado mostrado na tela
let tipoCurva = "line";

function desenhar(id, configuracao) {
  graficos[id]?.destroy();
  configuracao.options = { maintainAspectRatio: false, ...configuracao.options };
  graficos[id] = new Chart($(id), configuracao);
}

// Conversa com o servidor e transforma qualquer falha em uma mensagem
async function pedir(url, opcoes) {
  let resposta, corpo;
  try {
    resposta = await fetch(url, opcoes);
    corpo = await resposta.json();
  } catch {
    throw new Error("Sem resposta do servidor. Confira se o app.py está rodando.");
  }
  if (!resposta.ok) throw new Error(corpo.erro);
  return corpo;
}

const enviar = (url, dados) => pedir(url, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(dados),
});

// Cria uma linha de tabela usando textContent (seguro contra HTML digitado pelo usuário)
function linha(tabela, valores) {
  const tr = document.createElement("tr");
  for (const valor of valores) {
    const td = document.createElement("td");
    td.textContent = valor;
    tr.appendChild(td);
  }
  $(tabela).appendChild(tr);
  return tr;
}

form.addEventListener("submit", async (evento) => {
  evento.preventDefault();
  $("erro").textContent = "";
  const dados = Object.fromEntries(new FormData(form));
  try {
    mostrar(await enviar("/api/calcular", dados), dados);
    carregarHistorico();
  } catch (erro) {
    $("erro").textContent = erro.message;
    $("resultado").hidden = true;
    $("erro").scrollIntoView({ block: "center" });
  }
});

// ---------- Dados do mercadinho ----------
$("carregar").addEventListener("click", async () => {
  $("erro").textContent = "";
  try {
    const lista = await pedir("/api/mercadinho");
    $("mercadinho").hidden = false;
    $("produtos").replaceChildren();

    lista.forEach((item) => {
      const botao = document.createElement("button");
      botao.type = "button";
      botao.textContent = item.dados.produto;
      botao.onclick = () => selecionar(item, botao);
      $("produtos").appendChild(botao);
    });

    const ordem = [...lista].sort((a, b) => (b.resultado.economia ?? 0) - (a.resultado.economia ?? 0));
    desenhar("g-geral", {
      type: "bar",
      data: {
        labels: ordem.map((i) => i.dados.produto),
        datasets: [{ label: "Economia por ano (R$)", data: ordem.map((i) => i.resultado.economia ?? 0), backgroundColor: VERDE }],
      },
      options: { indexAxis: "y", plugins: { legend: { display: false } } },
    });

    // abre o produto com a maior economia
    const botoes = [...$("produtos").children];
    selecionar(ordem[0], botoes[lista.indexOf(ordem[0])]);
    $("mercadinho").scrollIntoView({ behavior: "smooth" });
  } catch (erro) {
    $("erro").textContent = erro.message;
  }
});

function selecionar(item, botao) {
  [...$("produtos").children].forEach((b) => b.classList.toggle("ativo", b === botao));
  for (const [campo, valor] of Object.entries(item.dados)) {
    form.elements[campo].value = valor === null ? "" : String(valor).replace(".", ",");
  }
  mostrar(item.resultado, item.dados);
}

// ---------- Resultado ----------
function mostrar(r, dados) {
  atual = {
    r,
    d: lerNumero(dados.demanda_anual),
    s: lerNumero(dados.custo_pedido),
    h: lerNumero(dados.custo_estoque),
    compra: lerNumero(dados.compra_atual),
    capacidade: lerNumero(dados.capacidade),
  };
  $("resultado").hidden = false;
  $("titulo").textContent = dados.produto;
  $("c-q").textContent = `${r.q_otimo} unid.`;
  $("c-custo").textContent = reais(r.custo_otimo);
  $("c-pedidos").textContent = numero(r.pedidos_por_ano);
  $("c-economia").textContent = r.economia === null || r.economia < 0 ? "—" : reais(r.economia);

  let obs = `Um pedido a cada ${numero(r.dias_entre_pedidos)} dias.`;
  if (r.limitado_pela_capacidade) obs += " O pedido foi limitado pela capacidade de estoque.";
  if (r.economia < 0) obs += " A compra atual passa da capacidade informada, por isso não há comparação de economia.";
  $("observacao").textContent = obs;

  $("passos").replaceChildren();
  r.passos.forEach((p) => {
    const li = document.createElement("li");
    li.textContent = p;
    $("passos").appendChild(li);
  });

  $("sens-pedido").replaceChildren();
  $("sens-dados").replaceChildren();
  r.sensibilidade_pedido.forEach((s) => linha("sens-pedido", [
    `${s.variacao > 0 ? "+" : ""}${s.variacao}%`, numero(s.q) + (atual.capacidade && s.q > atual.capacidade ? " (não cabe)" : ""), reais(s.custo), `${numero(s.aumento)}%`]));
  r.sensibilidade_dados.forEach((s) => linha("sens-dados", [s.dado, numero(s.menos20), numero(s.mais20)]));

  // controle deslizante
  const controle = $("controle");
  controle.min = Math.max(1, Math.floor(r.grafico[0].q));
  controle.max = Math.ceil(r.grafico[r.grafico.length - 1].q);
  controle.value = r.q_otimo;

  graficoCurva();
  testarPedido();
  graficosExtras();
}

const custoTotal = (q) => (atual.s * atual.d) / q + (atual.h * q) / 2;

let fixado = null;     // cenário guardado para comparação

function graficoCurva() {
  const { r, compra } = atual;
  const barras = tipoCurva === "bar";
  const pontos = barras ? r.grafico.filter((_, i) => i % 4 === 0) : r.grafico;
  const serie = (label, chave, cor, extra) => ({
    label,
    data: pontos.map((p) => (barras ? p[chave] : { x: p.q, y: p[chave] })),
    backgroundColor: cor,
    borderColor: cor,
    pointRadius: 0,
    stack: barras ? "custos" : label,
    ...extra,
  });
  const ponto = (label, q, y, cor, raio) => ({
    label, type: "scatter", data: [{ x: q, y }], backgroundColor: cor, borderColor: "#18261f",
    borderWidth: 2, pointRadius: raio, pointHoverRadius: raio + 2,
  });

  const datasets = [serie("Custo de pedir", "pedidos", AZUL, barras ? {} : { borderDash: [5, 4] }),
    serie("Custo de estocar", "estoque", LARANJA, barras ? {} : { borderDash: [5, 4] })];

  if (!barras) {
    datasets.unshift(serie("Custo total", "custo", VERDE));
    // o primeiro da lista é desenhado por cima
    datasets.unshift(
      { ...ponto("Teste", r.q_otimo, r.custo_otimo, "#18261f", 5), id: "teste" },
      ponto("Recomendado", r.q_otimo, r.custo_otimo, "#ffd166", 9));
    datasets.push({ id: "guia", label: "guia", data: [], borderColor: "#18261f", borderWidth: 1, pointRadius: 0 });
    if (r.custo_atual !== null) datasets.push(ponto("Compra atual", compra, r.custo_atual, "#c0392b", 6));
    const topo = Math.max(...r.grafico.map((p) => p.custo));
    if (atual.capacidade) {
      datasets.push({ label: "Capacidade", borderColor: "#c0392b", backgroundColor: "#c0392b", borderDash: [2, 3], pointRadius: 0,
        data: [{ x: atual.capacidade, y: 0 }, { x: atual.capacidade, y: topo }] });
    }
    if (fixado) {
      datasets.push({ label: `Fixado: ${fixado.nome}`, borderColor: "#8e5bb5", backgroundColor: "#8e5bb5", borderDash: [10, 5], pointRadius: 0,
        data: r.grafico.map((p) => ({ x: p.q, y: (fixado.s * fixado.d) / p.q + (fixado.h * p.q) / 2 })) });
    }
  }

  desenhar("g-curva", {
    type: tipoCurva,
    data: { labels: barras ? pontos.map((p) => Math.round(p.q)) : undefined, datasets },
    options: {
      interaction: { mode: barras ? "index" : "nearest", intersect: false },
      scales: {
        x: { type: barras ? "category" : "linear", stacked: barras, title: { display: true, text: "Unidades por pedido" },
          ...(barras ? {} : { min: r.grafico[0].q, max: r.grafico[r.grafico.length - 1].q,
            ticks: { callback: (v) => Math.round(v) } }) },
        y: { stacked: barras, beginAtZero: true, title: { display: true, text: "R$ por ano" } },
      },
      // clicar no gráfico também move o ponto de teste
      onClick: (evento, _, grafico) => {
        if (barras) return;
        $("controle").value = Math.round(grafico.scales.x.getValueForPixel(evento.x));
        testarPedido();
      },
      plugins: {
        legend: { labels: { usePointStyle: true, filter: (item) => item.text !== "guia" && item.text !== "Teste" } },
        tooltip: {
          filter: (item) => item.dataset.id !== "guia",
          callbacks: {
            title: (itens) => (itens.length ? `Pedido de ${numero(barras ? Number(itens[0].label) : itens[0].parsed.x)} unid.` : ""),
            label: (item) => `${item.dataset.label}: ${reais(item.parsed.y)}`,
          },
        },
      },
    },
  });
}

// Move o ponto na curva e explica o que muda
function testarPedido() {
  const q = Number($("controle").value);
  const custo = custoTotal(q);
  const diferenca = custo - atual.r.custo_otimo;

  let texto = `Pedindo ${q} por vez, o custo anual é ${reais(custo)}`;
  if (Math.abs(diferenca) < 0.005) {
    texto += ", o menor possível.";
  } else {
    const porcento = numero((Math.abs(diferenca) / atual.r.custo_otimo) * 100);
    texto += `, ${reais(Math.abs(diferenca))} a ${diferenca > 0 ? "mais" : "menos"} que o recomendado (${porcento}%)`;
    texto += atual.capacidade && q > atual.capacidade ? `, mas passa da capacidade de ${numero(atual.capacidade)}.` : ".";
  }
  $("teste").textContent = texto;

  const grafico = graficos["g-curva"];
  const marcador = grafico.data.datasets.find((s) => s.id === "teste");
  if (!marcador) return;   // visualização em barras não tem marcador
  marcador.data = [{ x: q, y: custo }];
  grafico.data.datasets.find((s) => s.id === "guia").data = [{ x: q, y: 0 }, { x: q, y: custo }];
  grafico.update("none");
}

function graficosExtras() {
  const { r, d, compra } = atual;

  desenhar("g-rosca", {
    type: "doughnut",
    data: { labels: ["Pedidos", "Estoque"], datasets: [{ data: [r.custo_pedidos, r.custo_estoque], backgroundColor: [AZUL, LARANJA] }] },
    options: { plugins: { tooltip: { callbacks: { label: (i) => `${i.label}: ${reais(i.parsed)}` } } } },
  });

  const temAtual = r.custo_atual !== null;
  desenhar("g-compara", {
    type: "bar",
    data: {
      labels: temAtual ? [`Hoje (${numero(compra)})`, `Recomendado (${r.q_otimo})`] : [`Recomendado (${r.q_otimo})`],
      datasets: [{ data: temAtual ? [r.custo_atual, r.custo_otimo] : [r.custo_otimo], backgroundColor: temAtual ? [CINZA, VERDE] : [VERDE] }],
    },
    options: { scales: { y: { beginAtZero: true } }, plugins: { legend: { display: false } } },
  });

  // Estoque no tempo: começa cheio, consome por dia e repõe quando zera
  const dente = (q) => {
    const intervalo = (365 * q) / d;
    const pontos = [];
    for (let inicio = 0; inicio < 90 && pontos.length < 400; inicio += intervalo) {
      const fim = Math.min(inicio + intervalo, 90);
      pontos.push({ x: inicio, y: q }, { x: fim, y: q - (d / 365) * (fim - inicio) });
    }
    return pontos;
  };
  const series = [{ label: "Recomendado", data: dente(r.q_otimo), borderColor: VERDE, backgroundColor: VERDE, pointRadius: 0 }];
  if (temAtual) series.push({ label: "Hoje", data: dente(compra), borderColor: CINZA, backgroundColor: CINZA, pointRadius: 0 });
  desenhar("g-estoque", {
    type: "line",
    data: { datasets: series },
    options: { scales: {
      x: { type: "linear", max: 90, title: { display: true, text: "Dias" } },
      y: { min: 0, title: { display: true, text: "Unidades" } },
    } },
  });
}

$("controle").addEventListener("input", testarPedido);
$("fixar").addEventListener("click", () => {
  fixado = { nome: $("titulo").textContent, d: atual.d, s: atual.s, h: atual.h };
  graficoCurva();
  testarPedido();
});
$("limpar").addEventListener("click", () => {
  fixado = null;
  graficoCurva();
  testarPedido();
});
document.querySelectorAll("[data-tipo]").forEach((botao) => {
  botao.addEventListener("click", () => {
    tipoCurva = botao.dataset.tipo;
    document.querySelectorAll("[data-tipo]").forEach((b) => b.classList.toggle("ativo", b === botao));
    graficoCurva();
    testarPedido();
  });
});

// ---------- Histórico ----------
async function carregarHistorico() {
  try {
    const registros = await pedir("/api/historico");
    $("historico").replaceChildren();
    for (const reg of registros) {
      const tr = linha("historico", [reg.produto, reg.q_otimo, reais(reg.custo_otimo), reg.criado_em]);
      const botao = document.createElement("button");
      botao.textContent = "Apagar";
      botao.onclick = async () => {
        if (!confirm(`Apagar o cálculo de ${reg.produto}?`)) return;
        try {
          await pedir(`/api/historico/${reg.id}`, { method: "DELETE" });
        } catch (erro) {
          $("aviso").textContent = erro.message;
        }
        carregarHistorico();
      };
      tr.insertCell().appendChild(botao);
    }
  } catch (erro) {
    $("aviso").textContent = erro.message;
  }
}

$("arquivo").addEventListener("change", async (evento) => {
  const corpo = new FormData();
  corpo.append("arquivo", evento.target.files[0]);
  try {
    const r = await pedir("/api/importar", { method: "POST", body: corpo });
    $("aviso").textContent = `${r.importados} produto(s) importado(s).`;
  } catch (erro) {
    $("aviso").textContent = erro.message;
  }
  evento.target.value = "";
  carregarHistorico();
});

carregarHistorico();