"""
Localizacao Otima de Transformador Rural - Interface Grafica
=============================================================
Baseado na dissertacao "Posicionamento de Transformadores para a
Melhoria de Instalacoes Eletricas em Propriedades Rurais"
(Rogerio Silva da Cunha, UFU, 2004).

Voce digita os pontos de consumo (posicao + demanda), clica em CALCULAR
e o programa mostra:
  - a localizacao otima do transformador (metodo do momento eletrico,
    Cap. III), com um mapa dos pontos;
  - a potencia comercial recomendada para o transformador;
  - a bitola dos condutores de cada ramal, queda de tensao e custo (Cap. IV).

Nao precisa instalar nada: usa apenas o tkinter, que ja vem com o Python.

Uso:
    python transformador_rural_gui.py
"""

from __future__ import annotations

import math
import webbrowser
import tkinter as tk
from dataclasses import dataclass
from tkinter import filedialog, messagebox, ttk

# =========================================================================
# DADOS DA DISSERTACAO (Tabelas 4.2, 4.3, 4.4 e 4.5) - aluminio nu CA
# =========================================================================
# bitola: (mm2, A com sol/sem vento, A sem sol/sem vento, A com sol/com vento,
#          A sem sol/com vento, Rca [ohm/km], Xl [ohm/km], custo [R$/m])
# A Tabela 4.5 termina em 397,5 MCM: acima disso o custo e None ("n/d").
CONDUTORES = {
    "6 AWG":     (13.30,  60,  65, 105, 110, 2.6476, 0.3904, 0.53),
    "4 AWG":     (21.15,  80,  90, 135, 145, 1.6667, 0.3740, 0.97),
    "2 AWG":     (33.63, 110, 125, 185, 195, 1.0466, 0.3576, 1.59),
    "1 AWG":     (42.41, 130, 150, 215, 225, 0.8301, 0.3478, 1.92),
    "1/0 AWG":   (53.49, 155, 175, 245, 260, 0.6594, 0.3379, 2.50),
    "2/0 AWG":   (67.42, 180, 205, 285, 305, 0.5217, 0.3314, 3.23),
    "3/0 AWG":   (85.03, 210, 245, 330, 350, 0.4134, 0.3215, 4.10),
    "4/0 AWG":   (107.23, 250, 290, 380, 410, 0.3281, 0.3130, 5.15),
    "250 MCM":   (126.37, 280, 325, 425, 455, 0.2785, 0.3025, 6.26),
    "266.8 MCM": (135.20, 290, 340, 440, 475, 0.2688, 0.3041, 6.71),
    "300 MCM":   (151.85, 320, 370, 475, 510, 0.2323, 0.2956, 7.52),
    "336.4 MCM": (170.48, 345, 400, 510, 550, 0.2073, 0.2913, 8.68),
    "350 MCM":   (177.62, 355, 410, 525, 565, 0.1991, 0.2897, 9.04),
    "397.5 MCM": (202.09, 390, 450, 570, 615, 0.1755, 0.2851, 10.28),
    "477 MCM":   (241.03, 440, 510, 640, 690, 0.1467, 0.2782, None),
    "500 MCM":   (252.89, 450, 530, 660, 710, 0.1398, 0.2762, None),
    "556.5 MCM": (281.07, 490, 570, 700, 760, 0.1260, 0.2723, None),
    "600 MCM":   (303.18, 510, 600, 740, 800, 0.1168, 0.2680, None),
}
ORDEM_BITOLAS = list(CONDUTORES.keys())
COL_AMPACIDADE, COL_RCA, COL_XL, COL_CUSTO = 1, 5, 6, 7

COEFICIENTE_T = {"monofasico_2_fios": 2, "monofasico_3_fios": 1, "trifasico": 1}  # Tab. 4.3
LIMITE_QUEDA_PADRAO = 7.0  # % - ramal alimentado por transformador proprio (NBR 5410)
POTENCIAS_COMERCIAIS = [5, 10, 15, 25, 30, 37.5, 45, 75, 112.5, 150, 225, 300]  # kVA
R_TERRA = 6371000.0  # m


# =========================================================================
# GEOMETRIA (GPS <-> X,Y local em metros)
# =========================================================================
def gps_para_xy(lat, lon, lat_ref, lon_ref):
    x = math.radians(lon - lon_ref) * R_TERRA * math.cos(math.radians(lat_ref))
    y = math.radians(lat - lat_ref) * R_TERRA
    return x, y


def xy_para_gps(x, y, lat_ref, lon_ref):
    lat = lat_ref + math.degrees(y / R_TERRA)
    lon = lon_ref + math.degrees(x / (R_TERRA * math.cos(math.radians(lat_ref))))
    return lat, lon


# =========================================================================
# CAP. III - LOCALIZACAO OTIMA (metodo do momento eletrico)
# =========================================================================
@dataclass
class Carga:
    nome: str
    x: float
    y: float
    demanda_kva: float
    cos_phi: float = 0.92
    tipo_circuito: str = "monofasico_2_fios"
    alimenta: str | None = None   # carga que recebe este ramal; None = direto ao trafo


def demandas_acumuladas(cargas):
    """Demanda que cada trecho carrega: a propria mais a das cargas cujo ramal passa por ela."""
    por_nome = {c.nome: c for c in cargas}
    filhos = {c.nome: [] for c in cargas}
    for c in cargas:
        if c.alimenta is not None:
            if c.alimenta not in por_nome:
                raise ValueError(f"'{c.nome}' é alimentada por '{c.alimenta}', que não existe.")
            filhos[c.alimenta].append(c.nome)
    acum = {}

    def calc(nome, pilha):
        if nome in pilha:
            raise ValueError(f"A topologia tem um ciclo envolvendo '{nome}'. "
                             "Pelo menos um ramal precisa chegar direto ao transformador.")
        if nome not in acum:
            acum[nome] = por_nome[nome].demanda_kva + sum(calc(f, pilha | {nome}) for f in filhos[nome])
        return acum[nome]

    for c in cargas:
        calc(c.nome, frozenset())
    return acum


def centro_de_carga(cargas, acum):
    """X0 = soma(Di*Xi)/soma(Di) (Eq. 3.17/3.18), usando so os ramais que chegam
    direto ao transformador, com a demanda acumulada (Tabela 3.8)."""
    terminais = [c for c in cargas if c.alimenta is None]
    soma = sum(acum[c.nome] for c in terminais)
    if soma <= 0:
        raise ValueError("A demanda total é zero.")
    return (sum(acum[c.nome] * c.x for c in terminais) / soma,
            sum(acum[c.nome] * c.y for c in terminais) / soma)


def potencia_comercial(kva):
    for p in POTENCIAS_COMERCIAIS:
        if p >= kva:
            return p
    return kva


# =========================================================================
# CAP. IV - DIMENSIONAMENTO DOS CONDUTORES
# =========================================================================
def corrente_projeto(demanda_kva, tensao, tipo):
    s_va = demanda_kva * 1000
    return s_va / (math.sqrt(3) * tensao) if tipo == "trifasico" else s_va / tensao


def corrente_motor_trifasico(cv, tensao, fp, rendimento):
    return cv * 736 / (math.sqrt(3) * tensao * fp * rendimento)  # 1 CV = 736 W (dissertacao)


def bitola_por_corrente(i_ficticia):
    for b in ORDEM_BITOLAS:
        if CONDUTORES[b][COL_AMPACIDADE] >= i_ficticia:
            return b
    return None


def queda_tensao_v(bitola, comprimento_m, corrente_a, cos_phi, tipo):
    """Eq. 4.1: dU = t * l[km] * I * (Rca*cos(phi) + Xl*sen(phi))."""
    d = CONDUTORES[bitola]
    sen_phi = math.sqrt(max(0.0, 1 - cos_phi ** 2))
    return COEFICIENTE_T[tipo] * comprimento_m / 1000 * corrente_a * (d[COL_RCA] * cos_phi + d[COL_XL] * sen_phi)


@dataclass
class Ramal:
    origem: str
    destino: str
    comprimento_m: float
    demanda_kva: float
    corrente_a: float
    bitola: str
    queda_v: float
    queda_pct: float
    custo: float | None
    atende: bool
    queda_acum_pct: float = 0.0


def dimensionar_trecho(i_proj, comp, cos_phi, tipo, tensao, sobrecarga, limite_pct):
    inicio = bitola_por_corrente(i_proj * sobrecarga)
    if inicio is None:
        return ORDEM_BITOLAS[-1], False
    for b in ORDEM_BITOLAS[ORDEM_BITOLAS.index(inicio):]:
        if queda_tensao_v(b, comp, i_proj, cos_phi, tipo) / tensao * 100 <= limite_pct:
            return b, True
    return ORDEM_BITOLAS[-1], False


def dimensionar_rede(cargas, acum, trafo, tensao, sobrecarga, limite_pct):
    por_nome = {c.nome: c for c in cargas}
    ramais = {}
    for c in cargas:
        if c.alimenta is None:
            dx, dy, destino = trafo[0], trafo[1], "Trafo"
        else:
            d = por_nome[c.alimenta]
            dx, dy, destino = d.x, d.y, d.nome
        comp = math.hypot(c.x - dx, c.y - dy)
        i_proj = corrente_projeto(acum[c.nome], tensao, c.tipo_circuito)
        bitola, ok = dimensionar_trecho(i_proj, comp, c.cos_phi, c.tipo_circuito, tensao, sobrecarga, limite_pct)
        au = queda_tensao_v(bitola, comp, i_proj, c.cos_phi, c.tipo_circuito)
        preco = CONDUTORES[bitola][COL_CUSTO]
        ramais[c.nome] = Ramal(c.nome, destino, comp, acum[c.nome], i_proj, bitola, au,
                               au / tensao * 100, preco * comp if preco is not None else None, ok)

    def acumulada(nome):
        prox = por_nome[nome].alimenta
        return ramais[nome].queda_pct + (acumulada(prox) if prox else 0.0)

    for nome, r in ramais.items():
        r.queda_acum_pct = acumulada(nome)
    return [ramais[c.nome] for c in cargas]


def validar_exemplos():
    """Refaz os exemplos numericos da dissertacao. Retorna [(nome, obtido, esperado, ok)]."""
    centros = [("D1", 20, 30, 1000), ("D2", 15, 40, 2000), ("D3", 30, 10, 2500),
               ("D4", 60, 70, 1500), ("D5", 10, 80, 3000)]
    ex1 = [Carga(n, x, y, d) for n, x, y, d in centros]
    x1, y1 = centro_de_carga(ex1, demandas_acumuladas(ex1))
    ex2 = [Carga(n, x, y, d, alimenta=("D2" if n in ("D1", "D3") else None)) for n, x, y, d in centros]
    x2, y2 = centro_de_carga(ex2, demandas_acumuladas(ex2))
    i_a = corrente_projeto(20, 220, "trifasico")
    i_m = corrente_motor_trifasico(25, 220, 0.91, 0.81)
    au = queda_tensao_v("2 AWG", 100, i_m, 0.91, "trifasico")
    numericos = [
        ("Tab. 3.6 - X0 [m]", x1, 24.50), ("Tab. 3.6 - Y0 [m]", y1, 48.00),
        ("Tab. 3.8 - X0 [m]", x2, 20.25), ("Tab. 3.8 - Y0 [m]", y2, 56.50),
        ("Item 4.2 - corrente 20 kVA, 220 V [A]", i_a, 52.49),
        ("Item 4.2 - corrente com +25% [A]", i_a * 1.25, 65.61),
        ("Item 4.3 - corrente do motor 25 CV [A]", i_m, 65.51),
        ("Item 4.3 - queda de tensão, 2 AWG, 100 m [V]", au, 7.21),
        ("Item 4.3 - queda de tensão [%]", au / 220 * 100, 3.28),
    ]
    saida = [(n, f"{o:.4f}", f"{e:.2f}", abs(o - e) <= 0.005) for n, o, e in numericos]
    for n, o, e in [("Item 4.2 - bitola sem sobrecarga", bitola_por_corrente(i_a), "6 AWG"),
                    ("Item 4.2 - bitola com sobrecarga", bitola_por_corrente(i_a * 1.25), "4 AWG")]:
        saida.append((n, str(o), e, o == e))
    return saida


# =========================================================================
# INTERFACE GRAFICA
# =========================================================================
BG = "#f3f5f8"
AZUL = "#1f5fbf"
AZUL_ESC = "#174a96"
AZUL_TOPO = "#12355b"
VERDE_BG = "#e8f5ec"
VERDE = "#1b7a3d"
VERMELHO = "#c0392b"
CINZA = "#5f6b7a"
FONTE = ("Segoe UI", 10)
FONTE_B = ("Segoe UI", 10, "bold")

TIPOS = {"Monofásico 2 fios": "monofasico_2_fios",
         "Monofásico 3 fios": "monofasico_3_fios",
         "Trifásico": "trifasico"}
TIPOS_INV = {v: k for k, v in TIPOS.items()}
TIPOS_CURTO = {"monofasico_2_fios": "Mono 2f", "monofasico_3_fios": "Mono 3f", "trifasico": "Trifas."}


def num(texto, rotulo):
    try:
        v = float(str(texto).strip().replace(",", "."))
    except ValueError:
        raise ValueError(f"'{rotulo}' precisa ser um número (você digitou: '{texto}').") from None
    if math.isnan(v) or math.isinf(v):
        raise ValueError(f"'{rotulo}' tem um valor inválido.")
    return v


# =========================================================================
# MEMORIA DE CALCULO (janela "Ver calculos")
# =========================================================================
def _tabela(cab, linhas, alin=None):
    """Monta uma tabela de texto alinhada. alin: string com 'l'/'r' por coluna."""
    alin = alin or "l" * len(cab)
    larg = [max(len(str(x)) for x in col) for col in zip(cab, *linhas)]

    def fm(vals):
        return "  ".join(str(v).ljust(w) if a == "l" else str(v).rjust(w) for v, w, a in zip(vals, larg, alin))
    return [fm(cab), "  ".join("-" * w for w in larg)] + [fm(l) for l in linhas]


def gerar_memoria(u, raw, esperado=None):
    """Refaz, passo a passo e com os numeros, tudo o que o programa calculou.
    Retorna [(titulo_da_aba, [(tag, texto), ...]), ...]."""
    cargas, p, ref, trafo, ramais = u["cargas"], u["p"], u["ref"], u["trafo"], u["ramais"]
    acum = demandas_acumuladas(cargas)
    por_nome = {c.nome: c for c in cargas}
    gps = ref is not None
    tabs = []

    def nova(titulo):
        linhas = []
        tabs.append((titulo, linhas))
        return lambda tag, txt="": linhas.append((tag, txt))

    def tab(add, cab, rows, alin=None):
        for l in _tabela(cab, rows, alin):
            add("mono", l)

    # ---------------------------------------------------------------- Dados
    a = nova("Dados")
    a("h1", "Dados de entrada")
    a("h2", "Parâmetros do projeto")
    a("mono", f"Tensão de fornecimento ......... {p['tensao']:g} V")
    a("mono", f"Fator de simultaneidade ........ {p['simult']:g}")
    a("mono", f"Folga do transformador ......... {p['margem'] * 100:g} %")
    a("mono", f"Sobrecarga admitida na corrente  {(p['sobrecarga'] - 1) * 100:g} %  (fator {p['sobrecarga']:g})")
    a("mono", f"Queda de tensão máxima por trecho {p['limite']:g} %")
    a("")
    a("h2", "Pontos de consumo")
    rows = []
    for r in raw:
        pos = (f"{fmt_lat(r['a'])}  {fmt_lon(r['b'])}" if gps else f"X={r['a']:g}  Y={r['b']:g}")
        rows.append((r["nome"], pos, f"{r['demanda']:g}", f"{r['fp']:g}", TIPOS_INV[r["tipo"]], r["alimenta"]))
    tab(a, ("Nome", "Posição", "kVA", "cos φ", "Circuito", "Segue para"), rows, "llrrll")

    # ---------------------------------------------------------- Localizacao
    a = nova("1. Localização")
    a("h1", "1. Localização ótima do transformador (Cap. III)")
    passo = 1
    if gps:
        o = cargas[0]
        a("h2", f"Passo {passo} - Converter GPS em metros")
        a("txt", f"A origem (0, 0) é o primeiro ponto ({o.nome}). Para áreas pequenas a curvatura da Terra "
                 "pode ser ignorada (dissertação, pp. 55-56):")
        a("mono", "  x = (lon - lon0) · π/180 · R · cos(lat0)      [Leste = +]")
        a("mono", "  y = (lat - lat0) · π/180 · R                  [Norte = +]")
        a("mono", f"  R = {R_TERRA:,.0f} m     lat0 = {ref[0]:.6f}°     lon0 = {ref[1]:.6f}°".replace(",", " "))
        a("")
        rows = [(c.nome, fmt_lat(r["a"]), fmt_lon(r["b"]), f"{c.x:.2f}", f"{c.y:.2f}") for c, r in zip(cargas, raw)]
        tab(a, ("Ponto", "Latitude", "Longitude", "x [m]", "y [m]"), rows, "lllrr")
        a("")
        passo += 1

    a("h2", f"Passo {passo} - Demanda acumulada em cada trecho (Tab. 3.7 → 3.8)")
    a("txt", "Cada ramal carrega a própria demanda mais a das cargas que passam por ele a caminho do trafo.")
    for c in cargas:
        filhos = [f.nome for f in cargas if f.alimenta == c.nome]
        expr = f"{c.demanda_kva:g}" + "".join(f" + {f}({acum[f]:g})" for f in filhos)
        a("mono", f"  {c.nome}: {expr} = {acum[c.nome]:g} kVA" if filhos
                  else f"  {c.nome}: {c.demanda_kva:g} kVA (ninguém passa por ela)")
    passo += 1
    a("")

    a("h2", f"Passo {passo} - Momento elétrico (Eq. 3.17 e 3.18)")
    a("txt", "Só entram na conta os ramais que chegam direto ao transformador, com a demanda acumulada:")
    a("mono", "  X0 = Σ(Di · Xi) / ΣDi          Y0 = Σ(Di · Yi) / ΣDi")
    a("")
    term = [c for c in cargas if c.alimenta is None]
    rows = [(c.nome, f"{acum[c.nome]:g}", f"{c.x:.2f}", f"{c.y:.2f}",
             f"{acum[c.nome] * c.x:.2f}", f"{acum[c.nome] * c.y:.2f}") for c in term]
    sd = sum(acum[c.nome] for c in term)
    sdx = sum(acum[c.nome] * c.x for c in term)
    sdy = sum(acum[c.nome] * c.y for c in term)
    rows.append(("SOMA", f"{sd:g}", "", "", f"{sdx:.2f}", f"{sdy:.2f}"))
    tab(a, ("Ramal", "Di [kVA]", "Xi [m]", "Yi [m]", "Di·Xi", "Di·Yi"), rows, "lrrrrr")
    a("")
    a("mono", f"  X0 = {sdx:.2f} / {sd:g} = {trafo[0]:.4f} m")
    a("mono", f"  Y0 = {sdy:.2f} / {sd:g} = {trafo[1]:.4f} m")
    a("")
    if gps:
        lat, lon = xy_para_gps(trafo[0], trafo[1], *ref)
        a("txt", "Voltando de metros para GPS (conta inversa do passo 1):")
        a("res", f"  Latitude  {fmt_lat(lat)}   ({lat:.6f})")
        a("res", f"  Longitude {fmt_lon(lon)}   ({lon:.6f})")
    else:
        a("res", f"  Transformador em X0 = {trafo[0]:.2f} m, Y0 = {trafo[1]:.2f} m")
    if esperado:
        ex, ey, nome = esperado
        ok = abs(trafo[0] - ex) <= 0.005 and abs(trafo[1] - ey) <= 0.005
        a("")
        a("res" if ok else "aviso", f"Conferência com a {nome} da dissertação: X0 = {ex:.2f}, Y0 = {ey:.2f}  →  "
                                    + ("CONFERE ✓" if ok else "DIVERGE ✗"))

    # ---------------------------------------------------------- Transformador
    a = nova("2. Transformador")
    a("h1", "2. Potência do transformador")
    total = sum(c.demanda_kva for c in cargas)
    calc = total * p["simult"] * (1 + p["margem"])
    a("h2", "Demanda instalada")
    a("mono", "  Soma de todas as cargas: " + " + ".join(f"{c.demanda_kva:g}" for c in cargas)
        + f" = {total:.2f} kVA")
    a("")
    a("h2", "Demanda de projeto")
    a("mono", "  S = soma × simultaneidade × (1 + folga)")
    a("mono", f"  S = {total:.2f} × {p['simult']:g} × (1 + {p['margem']:g}) = {calc:.2f} kVA")
    a("")
    a("h2", "Potência comercial")
    a("txt", "Menor potência normalizada que atende: " + ", ".join(f"{x:g}" for x in POTENCIAS_COMERCIAIS) + " kVA")
    a("res", f"  {calc:.2f} kVA  →  transformador de {potencia_comercial(calc):g} kVA")

    # ---------------------------------------------------------------- Ramais
    a = nova("3. Condutores")
    a("h1", "3. Dimensionamento dos condutores de cada ramal (Cap. IV)")
    a("txt", "Critério 1 - capacidade de corrente (Tab. 4.2, pior caso: com sol e sem vento, corrente × sobrecarga).")
    a("txt", "Critério 2 - queda de tensão (Eq. 4.1): ΔU = t · L[km] · I · (Rca·cos φ + Xl·sen φ).")
    a("txt", "Vale a maior bitola entre os dois critérios. t: mono 2 fios = 2; mono 3 fios = 1; trifásico = 1 (Tab. 4.3).")
    pct = {r.origem: r.queda_pct for r in ramais}
    custo_total = 0.0
    for c, r in zip(cargas, ramais):
        a("")
        a("h2", f"Ramal {r.origem} → {r.destino}")
        if c.alimenta is None:
            dx, dy = trafo
        else:
            dx, dy = por_nome[c.alimenta].x, por_nome[c.alimenta].y
        a("mono", f"  Comprimento: L = √[({c.x:.2f} - {dx:.2f})² + ({c.y:.2f} - {dy:.2f})²] = {r.comprimento_m:.2f} m")
        s_va = acum[c.nome] * 1000
        if c.tipo_circuito == "trifasico":
            a("mono", f"  Corrente:    I = S / (√3 · V) = {s_va:g} / (1,732 · {p['tensao']:g}) = {r.corrente_a:.2f} A")
        else:
            a("mono", f"  Corrente:    I = S / V = {s_va:g} / {p['tensao']:g} = {r.corrente_a:.2f} A")
        i_f = r.corrente_a * p["sobrecarga"]
        a("mono", f"  Fictícia:    I × {p['sobrecarga']:g} = {i_f:.2f} A")
        ini = bitola_por_corrente(i_f)
        if ini is None:
            a("aviso", "  Nenhuma bitola da Tab. 4.2 suporta essa corrente.")
        else:
            a("mono", f"  Pela corrente: {ini} ({CONDUTORES[ini][COL_AMPACIDADE]} A ≥ {i_f:.2f} A)")
            sen = math.sqrt(max(0.0, 1 - c.cos_phi ** 2))
            t = COEFICIENTE_T[c.tipo_circuito]
            a("mono", f"  Queda:       t = {t}   cos φ = {c.cos_phi:g}   sen φ = {sen:.4f}   "
                      f"limite = {p['limite']:g}% de {p['tensao']:g} V = {p['tensao'] * p['limite'] / 100:.2f} V")
            for b in ORDEM_BITOLAS[ORDEM_BITOLAS.index(ini):]:
                d = CONDUTORES[b]
                du = queda_tensao_v(b, r.comprimento_m, r.corrente_a, c.cos_phi, c.tipo_circuito)
                pc = du / p["tensao"] * 100
                ok = pc <= p["limite"]
                a("mono", f"     {b:<10} Rca={d[COL_RCA]:.4f} Xl={d[COL_XL]:.4f} → ΔU = {t}·{r.comprimento_m / 1000:.4f}·"
                          f"{r.corrente_a:.2f}·({d[COL_RCA]:.4f}·{c.cos_phi:g}+{d[COL_XL]:.4f}·{sen:.4f}) = "
                          f"{du:.2f} V = {pc:.2f}%  {'≤' if ok else '>'} {p['limite']:g}%  "
                          f"{'atende' if ok else 'não atende'}")
                if ok:
                    break
        if r.atende:
            a("res", f"  Bitola adotada: {r.bitola}   (queda no trecho {r.queda_v:.2f} V = {r.queda_pct:.2f}%)")
        else:
            a("aviso", f"  Nem a maior bitola da tabela ({r.bitola}) atende: use mais de um condutor ou reveja o layout.")
        preco = CONDUTORES[r.bitola][COL_CUSTO]
        if preco is not None:
            a("mono", f"  Custo:       {preco:.2f} R$/m × {r.comprimento_m:.2f} m = R$ {r.custo:.2f}")
            custo_total += r.custo
        else:
            a("mono", "  Custo:       n/d (a Tab. 4.5 só vai até 397,5 MCM)")
        cadeia, nome, partes = [], c.nome, []
        while nome is not None:
            partes.append(f"{pct[nome]:.2f}% ({nome}→{por_nome[nome].alimenta or 'Trafo'})")
            nome = por_nome[nome].alimenta
        soma = " + ".join(partes)
        a("mono", f"  Queda acumulada até o trafo: {soma} = {r.queda_acum_pct:.2f}%" if len(partes) > 1
                  else f"  Queda acumulada até o trafo: {r.queda_acum_pct:.2f}% (ramal direto)")
        if r.queda_acum_pct > p["limite"]:
            a("aviso", f"  Atenção: a queda total ({r.queda_acum_pct:.2f}%) passa do limite de {p['limite']:g}%.")
    a("")
    a("h2", "Resumo")
    tab(a, ("Trecho", "L [m]", "kVA", "I [A]", "Bitola", "Queda trecho", "Queda total", "Custo"),
        [(f"{r.origem}→{r.destino}", f"{r.comprimento_m:.1f}", f"{r.demanda_kva:.2f}", f"{r.corrente_a:.2f}",
          r.bitola, f"{r.queda_pct:.2f}%", f"{r.queda_acum_pct:.2f}%",
          f"R$ {r.custo:.2f}" if r.custo is not None else "n/d") for r in ramais], "lrrrlrrr")
    a("res", f"  Custo estimado dos condutores: R$ {custo_total:.2f}")
    return tabs


def memoria_em_texto(tabs):
    saida = []
    for titulo, linhas in tabs:
        saida.append("=" * 78)
        saida.append(titulo.upper())
        saida.append("=" * 78)
        saida.extend(t for _, t in linhas)
        saida.append("")
    return "\n".join(saida)


class MemoriaCalculo(tk.Toplevel):
    """Janela com uma aba por etapa do calculo."""

    def __init__(self, pai, tabs):
        super().__init__(pai)
        self.title("Memória de cálculo")
        self.geometry("1000x680")
        self.minsize(640, 400)
        self.configure(bg=BG)
        self.tabs = tabs
        base = ttk.Frame(self, padding=8)
        base.pack(fill="both", expand=True)
        rod = ttk.Frame(base)
        rod.pack(side="bottom", fill="x", pady=(8, 0))
        ttk.Button(rod, text="Fechar", command=self.destroy).pack(side="right")
        ttk.Button(rod, text="Salvar como .txt", command=self.salvar).pack(side="right", padx=6)
        ttk.Button(rod, text="Copiar tudo", command=self.copiar).pack(side="right")
        nb = ttk.Notebook(base)
        nb.pack(fill="both", expand=True)
        for titulo, linhas in tabs:
            f = ttk.Frame(nb)
            nb.add(f, text=f"  {titulo}  ")
            t = tk.Text(f, wrap="none", font=("Consolas", 10), bg="white", relief="flat", padx=12, pady=10,
                        borderwidth=0, cursor="arrow")
            sy = ttk.Scrollbar(f, orient="vertical", command=t.yview)
            sx = ttk.Scrollbar(f, orient="horizontal", command=t.xview)
            t.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
            sy.pack(side="right", fill="y")
            sx.pack(side="bottom", fill="x")
            t.pack(side="left", fill="both", expand=True)
            t.tag_configure("h1", font=("Segoe UI", 15, "bold"), foreground=AZUL_TOPO, spacing1=4, spacing3=8)
            t.tag_configure("h2", font=("Segoe UI", 11, "bold"), foreground=AZUL, spacing1=8, spacing3=3)
            t.tag_configure("txt", font=("Segoe UI", 10), foreground="#333333")
            t.tag_configure("mono", font=("Consolas", 10), foreground="#222222")
            t.tag_configure("res", font=("Consolas", 10, "bold"), foreground=VERDE, background=VERDE_BG)
            t.tag_configure("aviso", font=("Consolas", 10, "bold"), foreground=VERMELHO)
            for tag, txt in linhas:
                t.insert("end", txt + "\n", tag or "txt")
            t.configure(state="disabled")
        self.transient(pai)
        self.focus_set()

    def copiar(self):
        self.clipboard_clear()
        self.clipboard_append(memoria_em_texto(self.tabs))

    def salvar(self):
        caminho = filedialog.asksaveasfilename(parent=self, defaultextension=".txt", initialfile="memoria_de_calculo.txt",
                                               filetypes=[("Texto", "*.txt")])
        if caminho:
            with open(caminho, "w", encoding="utf-8") as f:
                f.write(memoria_em_texto(self.tabs))


def fmt_lat(v, casas=6):
    return f"{abs(v):.{casas}f}° {'N' if v >= 0 else 'S'}"


def fmt_lon(v, casas=6):
    return f"{abs(v):.{casas}f}° {'L' if v >= 0 else 'O'}"


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Transformador Rural - Localização Ótima")
        self.configure(bg=BG)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w, h = min(1320, sw - 40), min(820, sh - 80)
        self.geometry(f"{w}x{h}+{max(0, (sw - w) // 2)}+{max(0, (sh - h) // 2 - 20)}")
        self.minsize(1000, 600)
        try:
            self.state("zoomed")          # Windows: abre maximizada
        except tk.TclError:
            pass

        self.cargas_raw: list[dict] = []   # dados validados de cada ponto
        self.ultimo = None                 # resultado do ultimo calculo
        self.esperado = None               # (X0, Y0, nome) do exemplo da dissertacao carregado
        self._mapa_grande = None
        self.modo = tk.StringVar(value="gps")
        self._modo_ant = "gps"

        self._estilo()
        self._menu()
        self._construir()
        self._atualizar_rotulos()
        self.desenhar()

    # ------------------------------------------------------------ estilo
    def _estilo(self):
        st = ttk.Style(self)
        try:
            st.theme_use("clam")
        except tk.TclError:
            pass
        st.configure(".", background=BG, font=FONTE)
        st.configure("TLabel", background=BG)
        st.configure("TLabelframe", background=BG, bordercolor="#c9d1db")
        st.configure("TLabelframe.Label", background=BG, foreground=AZUL_TOPO, font=FONTE_B)
        st.configure("TRadiobutton", background=BG)
        st.configure("TButton", padding=5)
        st.configure("Accent.TButton", background=AZUL, foreground="white", font=("Segoe UI", 11, "bold"), padding=9)
        st.map("Accent.TButton", background=[("active", AZUL_ESC), ("pressed", AZUL_ESC)])
        st.configure("Treeview", rowheight=24, background="white", fieldbackground="white")
        st.configure("Treeview.Heading", font=FONTE_B, background="#dfe5ec")
        st.map("Treeview", background=[("selected", "#cfe0fa")], foreground=[("selected", "black")])

    def _menu(self):
        barra = tk.Menu(self)
        ex = tk.Menu(barra, tearoff=0)
        ex.add_command(label="Dissertação - Tab. 3.6 (ramais diretos, em metros)", command=self.exemplo_dissertacao_36)
        ex.add_command(label="Dissertação - Tab. 3.8 (com acúmulo de demanda, em metros)", command=self.exemplo_dissertacao)
        ex.add_command(label="5 sensores com GPS", command=self.exemplo_gps)
        barra.add_cascade(label="Exemplos", menu=ex)
        aj = tk.Menu(barra, tearoff=0)
        aj.add_command(label="Validar com os exemplos da dissertação", command=self.mostrar_validacao)
        aj.add_command(label="Como usar", command=self.mostrar_ajuda)
        barra.add_cascade(label="Ajuda", menu=aj)
        self.config(menu=barra)

    # --------------------------------------------------------- construcao
    def _construir(self):
        topo = tk.Frame(self, bg=AZUL_TOPO)
        topo.pack(fill="x")
        tk.Label(topo, text="Localização Ótima do Transformador", bg=AZUL_TOPO, fg="white",
                 font=("Segoe UI", 12, "bold")).pack(side="left", padx=(14, 12), pady=5)
        tk.Label(topo, text="Método do momento elétrico + dimensionamento dos ramais "
                            "(dissertação de Rogério Silva da Cunha, UFU, 2004)",
                 bg=AZUL_TOPO, fg="#b9cbe3", font=("Segoe UI", 9)).pack(side="left", pady=5)

        corpo = ttk.PanedWindow(self, orient="horizontal")
        corpo.pack(fill="both", expand=True, padx=10, pady=(8, 6))
        esq = ttk.Frame(corpo)
        dire = ttk.Frame(corpo)
        corpo.add(esq, weight=0)
        corpo.add(dire, weight=1)
        self._construir_esquerda(esq)
        self._construir_direita(dire)

    def _construir_esquerda(self, pai):
        # 1. modo
        f1 = ttk.LabelFrame(pai, text=" 1. Como você vai informar as posições? ", padding=8)
        f1.pack(fill="x")
        ttk.Radiobutton(f1, text="GPS (latitude / longitude)", variable=self.modo, value="gps",
                        command=self._ao_trocar_modo).pack(side="left", padx=(0, 18))
        ttk.Radiobutton(f1, text="Metros (X / Y)", variable=self.modo, value="xy",
                        command=self._ao_trocar_modo).pack(side="left")
        ttk.Button(f1, text="Exemplo Tab. 3.8", command=self.exemplo_dissertacao).pack(side="right")
        ttk.Button(f1, text="Exemplo Tab. 3.6", command=self.exemplo_dissertacao_36).pack(side="right", padx=6)

        # 2. pontos
        f2 = ttk.LabelFrame(pai, text=" 2. Pontos de consumo ", padding=8)
        # f2 e empacotado no fim, depois dos widgets fixos no rodape
        self.v_nome, self.v_a, self.v_b = tk.StringVar(), tk.StringVar(), tk.StringVar()
        self.v_hem_lat = tk.StringVar(value="Sul")
        self.v_hem_lon = tk.StringVar(value="Oeste")
        self.v_dem, self.v_fp = tk.StringVar(), tk.StringVar(value="0.92")
        self.v_tipo = tk.StringVar(value="Monofásico 2 fios")
        self.v_alim = tk.StringVar(value="trafo")

        form = ttk.Frame(f2)
        form.pack(fill="x")
        for c in range(3):
            form.columnconfigure(c, weight=1, uniform="f")
        self.lbl_a, self.lbl_b = ttk.Label(form), ttk.Label(form)
        ttk.Label(form, text="Nome do ponto").grid(row=0, column=0, sticky="w")
        self.lbl_a.grid(row=0, column=1, sticky="w", padx=(6, 0))
        self.lbl_b.grid(row=0, column=2, sticky="w", padx=(6, 0))
        self.e_nome = ttk.Entry(form, textvariable=self.v_nome)
        self.e_nome.grid(row=1, column=0, sticky="ew")
        self.fr_a, self.fr_b = ttk.Frame(form), ttk.Frame(form)
        self.fr_a.grid(row=1, column=1, sticky="ew", padx=(6, 0))
        self.fr_b.grid(row=1, column=2, sticky="ew", padx=(6, 0))
        self.c_hem_lat = ttk.Combobox(self.fr_a, textvariable=self.v_hem_lat, values=["Norte", "Sul"],
                                      state="readonly", width=6)
        self.c_hem_lon = ttk.Combobox(self.fr_b, textvariable=self.v_hem_lon, values=["Leste", "Oeste"],
                                      state="readonly", width=6)
        ttk.Entry(self.fr_a, textvariable=self.v_a, width=6).pack(side="left", fill="x", expand=True)
        ttk.Entry(self.fr_b, textvariable=self.v_b, width=6).pack(side="left", fill="x", expand=True)
        ttk.Label(form, text="Demanda [kVA]").grid(row=2, column=0, sticky="w", pady=(6, 0))
        ttk.Label(form, text="Fator de potência").grid(row=2, column=1, sticky="w", padx=(6, 0), pady=(6, 0))
        ttk.Label(form, text="Tipo de circuito").grid(row=2, column=2, sticky="w", padx=(6, 0), pady=(6, 0))
        ttk.Entry(form, textvariable=self.v_dem).grid(row=3, column=0, sticky="ew")
        ttk.Entry(form, textvariable=self.v_fp).grid(row=3, column=1, sticky="ew", padx=(6, 0))
        ttk.Combobox(form, textvariable=self.v_tipo, values=list(TIPOS), state="readonly").grid(
            row=3, column=2, sticky="ew", padx=(6, 0))
        ttk.Label(form, text="Ramal segue para (trafo ou outra carga)").grid(
            row=4, column=0, columnspan=2, sticky="w", pady=(6, 0))
        self.c_alim = ttk.Combobox(form, textvariable=self.v_alim, values=["trafo"], state="readonly")
        self.c_alim.grid(row=5, column=0, sticky="ew")

        bots = ttk.Frame(form)
        bots.grid(row=5, column=1, columnspan=2, sticky="e", padx=(6, 0))
        ttk.Button(bots, text="Adicionar", command=self.adicionar).pack(side="left")
        ttk.Button(bots, text="Atualizar", command=self.atualizar).pack(side="left", padx=6)
        ttk.Button(bots, text="Remover", command=self.remover).pack(side="left")

        cols = ("nome", "a", "b", "dem", "tipo", "fp", "alim")
        self.tree = ttk.Treeview(f2, columns=cols, show="headings", height=4, selectmode="browse")
        larg = {"nome": 70, "a": 85, "b": 85, "dem": 60, "tipo": 60, "fp": 40, "alim": 60}
        for c in cols:
            self.tree.column(c, width=larg[c], anchor="center", stretch=True)
        self.tree.pack(fill="both", expand=True, pady=(8, 0))
        self.tree.bind("<<TreeviewSelect>>", self._ao_selecionar)

        # 3. parametros
        f3 = ttk.LabelFrame(pai, text=" 3. Parâmetros do projeto ", padding=8)
        # f3 e empacotado depois dos botoes (ver abaixo)
        self.p_tensao = tk.StringVar(value="220")
        self.p_simult = tk.StringVar(value="1")
        self.p_margem = tk.StringVar(value="20")
        self.p_sobre = tk.StringVar(value="25")
        self.p_limite = tk.StringVar(value=str(LIMITE_QUEDA_PADRAO))
        campos = [("Tensão [V]", self.p_tensao), ("Simult. (0-1)", self.p_simult),
                  ("Folga trafo [%]", self.p_margem), ("Sobrecarga [%]", self.p_sobre),
                  ("Queda máx. [%]", self.p_limite)]
        for i, (txt, var) in enumerate(campos):
            f3.columnconfigure(i, weight=1, uniform="p")
            ttk.Label(f3, text=txt).grid(row=0, column=i, sticky="w", padx=(0 if i == 0 else 5, 0))
            ttk.Entry(f3, textvariable=var, width=8).grid(row=1, column=i, sticky="ew",
                                                          padx=(0 if i == 0 else 5, 0))

        # Rodape fixo: botoes e parametros ficam sempre visiveis; a lista de pontos encolhe se faltar espaco
        ttk.Button(pai, text="Limpar tudo", command=self.limpar).pack(side="bottom", fill="x", pady=(6, 0))
        ttk.Button(pai, text="CALCULAR LOCALIZAÇÃO ÓTIMA", style="Accent.TButton",
                   command=self.calcular).pack(side="bottom", fill="x", pady=(10, 0))
        f3.pack(side="bottom", fill="x")
        f2.pack(fill="both", expand=True, pady=6)

    def _construir_direita(self, pai):
        # cartao do resultado
        self.card = tk.Frame(pai, bg=VERDE_BG, highlightbackground="#a9d5b5", highlightthickness=1)
        self.card.pack(fill="x")
        tk.Label(self.card, text="LOCALIZAÇÃO ÓTIMA DO TRANSFORMADOR", bg=VERDE_BG, fg=VERDE,
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=14, pady=(10, 0))
        self.lbl_res = tk.Label(self.card, text="Preencha os pontos e clique em CALCULAR.", bg=VERDE_BG,
                                fg="#2c3e50", font=("Consolas", 15, "bold"), justify="left")
        self.lbl_res.pack(anchor="w", padx=14, pady=(2, 4))
        self.lbl_pot = tk.Label(self.card, text="", bg=VERDE_BG, fg="#2c3e50", font=FONTE, justify="left",
                                wraplength=760)
        self.lbl_pot.pack(anchor="w", padx=14)
        self.lbl_conf = tk.Label(self.card, text="", bg=VERDE_BG, fg=VERDE, font=FONTE_B, justify="left",
                                 wraplength=760)
        self.lbl_conf.pack(anchor="w", padx=14, pady=(4, 0))
        linha = tk.Frame(self.card, bg=VERDE_BG)
        linha.pack(anchor="w", padx=14, pady=(6, 10))
        ttk.Button(linha, text="Calcular", style="Accent.TButton", command=self.calcular).pack(side="left", padx=(0, 10))
        self.b_copiar = ttk.Button(linha, text="Copiar", command=self.copiar, state="disabled")
        self.b_copiar.pack(side="left")
        self.b_mapa = ttk.Button(linha, text="Google Maps", command=self.abrir_mapa, state="disabled")
        self.b_mapa.pack(side="left", padx=4)
        ttk.Button(linha, text="Ampliar mapa", command=self.abrir_mapa_grande).pack(side="left")
        self.b_calc = ttk.Button(linha, text="Ver cálculos", command=self.ver_calculos, state="disabled")
        self.b_calc.pack(side="left", padx=4)

        # mapa
        fm = ttk.LabelFrame(pai, text=" Mapa dos pontos - clique para ampliar (círculo = carga; quadrado vermelho = transformador) ",
                            padding=4)
        # fm e empacotado depois da tabela de ramais (ela tem prioridade de espaco)
        self.canvas = tk.Canvas(fm, bg="white", highlightthickness=0, height=240)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda e: self.desenhar())
        self.canvas.bind("<Button-1>", self.abrir_mapa_grande)
        self.canvas.config(cursor="hand2")

        # ramais
        fr = ttk.LabelFrame(pai, text=" Condutores de cada ramal (Cap. IV) ", padding=4)
        fr.pack(side="bottom", fill="x")
        fm.pack(fill="both", expand=True, pady=6)
        cols = ("trecho", "comp", "dem", "corr", "bitola", "queda", "acum", "custo")
        self.tr = ttk.Treeview(fr, columns=cols, show="headings", height=5, selectmode="none")
        for c, t, w in [("trecho", "Trecho", 135), ("comp", "Comp. m", 64), ("dem", "kVA", 46),
                        ("corr", "Corr. A", 60), ("bitola", "Bitola", 62),
                        ("queda", "Queda trecho", 100), ("acum", "Queda total", 90),
                        ("custo", "Custo", 68)]:
            self.tr.heading(c, text=t)
            self.tr.column(c, width=w, minwidth=40, anchor="center", stretch=True)
        self.tr.tag_configure("ruim", foreground=VERMELHO)
        self.tr.pack(fill="x")
        self.lbl_aviso = tk.Label(fr, text="", fg=VERMELHO, bg=BG, font=FONTE, justify="left", wraplength=780)
        self.lbl_aviso.pack(anchor="w", pady=(4, 0))
        self.lbl_nota = tk.Label(fr, text="", fg=CINZA, bg=BG, font=("Segoe UI", 9), justify="left")
        self.lbl_nota.pack(anchor="w")

    # ------------------------------------------------------------ modo
    def _atualizar_rotulos(self):
        gps = self.modo.get() == "gps"
        self.lbl_a.config(text="Latitude" if gps else "X [m]")
        self.lbl_b.config(text="Longitude" if gps else "Y [m]")
        for cb in (self.c_hem_lat, self.c_hem_lon):
            if gps:
                cb.pack(side="left", padx=(3, 0))
            else:
                cb.pack_forget()
        for col, txt in [("nome", "Nome"), ("a", "Latitude" if gps else "X [m]"),
                         ("b", "Longitude" if gps else "Y [m]"), ("dem", "kVA"), ("tipo", "Circuito"),
                         ("fp", "cos φ"), ("alim", "Segue p/")]:
            self.tree.heading(col, text=txt)

    def _ao_trocar_modo(self):
        novo = self.modo.get()
        if novo == self._modo_ant:
            return
        if self.cargas_raw:
            if not messagebox.askyesno("Trocar o modo", "Trocar o modo apaga os pontos já cadastrados "
                                                         "(as posições teriam outro significado).\n\nContinuar?"):
                self.modo.set(self._modo_ant)
                return
            self.cargas_raw.clear()
            self._limpar_resultado()
            self._refresh_tree()
        self._modo_ant = novo
        self._atualizar_rotulos()
        self._limpar_form()
        self.desenhar()

    # ------------------------------------------------------------ pontos
    def _ler_form(self, editando: int | None = None) -> dict:
        nome = self.v_nome.get().strip()
        if not nome:
            raise ValueError("Informe o nome do ponto.")
        if nome.lower() == "trafo":
            raise ValueError("'trafo' é um nome reservado. Escolha outro.")
        for i, r in enumerate(self.cargas_raw):
            if r["nome"] == nome and i != editando:
                raise ValueError(f"Já existe um ponto chamado '{nome}'.")
        gps = self.modo.get() == "gps"
        a = num(self.v_a.get(), "Latitude" if gps else "X")
        if gps:
            if a < 0:  # sinal digitado vale como Sul
                self.v_hem_lat.set("Sul")
            a = abs(a)
            if a > 90:
                raise ValueError("A latitude deve estar entre 0 e 90 graus (escolha Norte ou Sul).")
            if self.v_hem_lat.get() == "Sul":
                a = -a
        b = num(self.v_b.get(), "Longitude" if gps else "Y")
        if gps:
            if b < 0:  # sinal digitado vale como Oeste
                self.v_hem_lon.set("Oeste")
            b = abs(b)
            if b > 180:
                raise ValueError("A longitude deve estar entre 0 e 180 graus (escolha Leste ou Oeste).")
            if self.v_hem_lon.get() == "Oeste":
                b = -b
        dem = num(self.v_dem.get(), "Demanda")
        if dem <= 0:
            raise ValueError("A demanda precisa ser maior que zero.")
        fp = num(self.v_fp.get(), "Fator de potência")
        if not 0 < fp <= 1:
            raise ValueError("O fator de potência deve estar entre 0 (exclusivo) e 1.")
        alim = self.v_alim.get() or "trafo"
        if alim == nome:
            raise ValueError("Um ramal não pode seguir para ele mesmo.")
        return dict(nome=nome, a=a, b=b, demanda=dem, fp=fp, tipo=TIPOS[self.v_tipo.get()], alimenta=alim)

    def adicionar(self):
        try:
            r = self._ler_form()
        except ValueError as e:
            messagebox.showwarning("Dados inválidos", str(e))
            return
        self.cargas_raw.append(r)
        self._depois_de_editar()
        self._limpar_form()

    def _indice_selecionado(self):
        sel = self.tree.selection()
        return int(sel[0]) if sel else None

    def atualizar(self):
        i = self._indice_selecionado()
        if i is None:
            messagebox.showinfo("Atualizar", "Clique primeiro em um ponto da tabela.")
            return
        try:
            r = self._ler_form(editando=i)
        except ValueError as e:
            messagebox.showwarning("Dados inválidos", str(e))
            return
        antigo = self.cargas_raw[i]["nome"]
        self.cargas_raw[i] = r
        if antigo != r["nome"]:
            for o in self.cargas_raw:
                if o["alimenta"] == antigo:
                    o["alimenta"] = r["nome"]
        self._depois_de_editar()

    def remover(self):
        i = self._indice_selecionado()
        if i is None:
            messagebox.showinfo("Remover", "Clique primeiro em um ponto da tabela.")
            return
        nome = self.cargas_raw.pop(i)["nome"]
        for o in self.cargas_raw:
            if o["alimenta"] == nome:
                o["alimenta"] = "trafo"
        self._depois_de_editar()
        self._limpar_form()

    def _depois_de_editar(self):
        self.esperado = None
        self._limpar_resultado()
        self._refresh_tree()
        self.desenhar()

    def _refresh_tree(self):
        self.tree.delete(*self.tree.get_children())
        gps = self.modo.get() == "gps"
        for i, r in enumerate(self.cargas_raw):
            va = fmt_lat(r["a"]) if gps else f"{r['a']:.2f}"
            vb = fmt_lon(r["b"]) if gps else f"{r['b']:.2f}"
            self.tree.insert("", "end", iid=str(i), values=(
                r["nome"], va, vb, f"{r['demanda']:g}",
                TIPOS_CURTO[r["tipo"]], f"{r['fp']:g}", r["alimenta"]))
        self.c_alim["values"] = ["trafo"] + [r["nome"] for r in self.cargas_raw]

    def _ao_selecionar(self, _e=None):
        i = self._indice_selecionado()
        if i is None or i >= len(self.cargas_raw):
            return
        r = self.cargas_raw[i]
        self.v_nome.set(r["nome"])
        if self.modo.get() == "gps":
            self.v_a.set(repr(abs(r["a"])))
            self.v_b.set(repr(abs(r["b"])))
            self.v_hem_lat.set("Norte" if r["a"] >= 0 else "Sul")
            self.v_hem_lon.set("Leste" if r["b"] >= 0 else "Oeste")
        else:
            self.v_a.set(repr(r["a"]))
            self.v_b.set(repr(r["b"]))
        self.v_dem.set(f"{r['demanda']:g}")
        self.v_fp.set(f"{r['fp']:g}")
        self.v_tipo.set(TIPOS_INV[r["tipo"]])
        self.v_alim.set(r["alimenta"])

    def _limpar_form(self):
        self.tree.selection_remove(self.tree.selection())
        self.v_nome.set(f"D{len(self.cargas_raw) + 1}")
        for v in (self.v_a, self.v_b, self.v_dem):
            v.set("")
        self.v_fp.set("0.92")
        self.v_tipo.set("Monofásico 2 fios")
        self.v_alim.set("trafo")
        self.e_nome.focus_set()

    def limpar(self):
        if self.cargas_raw and not messagebox.askyesno("Limpar tudo", "Apagar todos os pontos?"):
            return
        self.cargas_raw.clear()
        self._depois_de_editar()
        self._limpar_form()

    # ------------------------------------------------------------ exemplos
    def _carregar(self, modo, linhas, esperado=None):
        self.modo.set(modo)
        self._modo_ant = modo
        self._atualizar_rotulos()
        self.cargas_raw = [dict(nome=n, a=a, b=b, demanda=d, fp=0.92, tipo="monofasico_2_fios", alimenta=al)
                           for n, a, b, d, al in linhas]
        self._depois_de_editar()
        self._limpar_form()
        self.esperado = esperado
        self.calcular()

    def exemplo_dissertacao_36(self):
        """Tabela 3.6: ramais todos diretos ao transformador. Dissertacao: X0 = 24,50 m; Y0 = 48,00 m."""
        if self.cargas_raw and not messagebox.askyesno("Exemplo", "Isto substitui os pontos atuais. Continuar?"):
            return
        self._carregar("xy", [("D1", 20, 30, 1.0, "trafo"), ("D2", 15, 40, 2.0, "trafo"),
                              ("D3", 30, 10, 2.5, "trafo"), ("D4", 60, 70, 1.5, "trafo"),
                              ("D5", 10, 80, 3.0, "trafo")],
                       esperado=(24.50, 48.00, "Tab. 3.6"))

    def exemplo_dissertacao(self):
        """Tabela 3.8: D1 e D3 passam por D2 (acumulo de demanda). Dissertacao: X0 = 20,25 m; Y0 = 56,50 m."""
        if self.cargas_raw and not messagebox.askyesno("Exemplo", "Isto substitui os pontos atuais. Continuar?"):
            return
        self._carregar("xy", [("D1", 20, 30, 1.0, "D2"), ("D2", 15, 40, 2.0, "trafo"),
                              ("D3", 30, 10, 2.5, "D2"), ("D4", 60, 70, 1.5, "trafo"),
                              ("D5", 10, 80, 3.0, "trafo")],
                       esperado=(20.25, 56.50, "Tab. 3.8"))

    def exemplo_gps(self):
        if self.cargas_raw and not messagebox.askyesno("Exemplo", "Isto substitui os pontos atuais. Continuar?"):
            return
        self._carregar("gps", [("Sensor 1", -18.798867, -49.647197, 8.57, "trafo"),
                               ("Sensor 2", -18.798994, -49.647392, 0.104, "trafo"),
                               ("Sensor 3", -18.798781, -49.647644, 5.66, "trafo"),
                               ("Sensor 4", -18.798586, -49.647328, 2.26, "trafo"),
                               ("Sensor 5", -18.799350, -49.647556, 1.04, "trafo")])

    # ------------------------------------------------------------ calculo
    def _montar_cargas(self):
        if not self.cargas_raw:
            raise ValueError("Adicione pelo menos um ponto de consumo.")
        gps = self.modo.get() == "gps"
        ref, cargas = None, []
        for r in self.cargas_raw:
            if gps:
                if ref is None:
                    ref = (r["a"], r["b"])
                x, y = gps_para_xy(r["a"], r["b"], *ref)
            else:
                x, y = r["a"], r["b"]
            cargas.append(Carga(r["nome"], x, y, r["demanda"], r["fp"], r["tipo"],
                                None if r["alimenta"] == "trafo" else r["alimenta"]))
        return cargas, ref

    def _ler_parametros(self):
        tensao = num(self.p_tensao.get(), "Tensão")
        simult = num(self.p_simult.get(), "Simultaneidade")
        margem = num(self.p_margem.get(), "Folga do trafo")
        sobre = num(self.p_sobre.get(), "Sobrecarga")
        limite = num(self.p_limite.get(), "Queda máxima")
        if tensao <= 0:
            raise ValueError("A tensão precisa ser maior que zero.")
        if not 0 < simult <= 1:
            raise ValueError("A simultaneidade deve estar entre 0 (exclusivo) e 1.")
        if margem < 0 or sobre < 0:
            raise ValueError("Folga e sobrecarga não podem ser negativas.")
        if limite <= 0:
            raise ValueError("A queda máxima precisa ser maior que zero.")
        return dict(tensao=tensao, simult=simult, margem=margem / 100, sobrecarga=1 + sobre / 100, limite=limite)

    def calcular(self):
        try:
            cargas, ref = self._montar_cargas()
            p = self._ler_parametros()
            acum = demandas_acumuladas(cargas)
            trafo = centro_de_carga(cargas, acum)
            ramais = dimensionar_rede(cargas, acum, trafo, p["tensao"], p["sobrecarga"], p["limite"])
        except ValueError as e:
            messagebox.showwarning("Não foi possível calcular", str(e))
            return
        self.ultimo = dict(cargas=cargas, ref=ref, trafo=trafo, ramais=ramais, p=p, gps=ref is not None)
        self._mostrar_resultado(cargas, trafo, ramais, p, ref)
        self.desenhar()

    def _mostrar_resultado(self, cargas, trafo, ramais, p, ref):
        x0, y0 = trafo
        if self.esperado:
            ex, ey, nome = self.esperado
            ok = abs(x0 - ex) <= 0.005 and abs(y0 - ey) <= 0.005
            self.lbl_conf.config(
                text=f"{nome} da dissertação: X0 = {ex:.2f} m, Y0 = {ey:.2f} m   →   "
                     + ("CONFERE ✓" if ok else "DIVERGE ✗"),
                fg=VERDE if ok else VERMELHO)
        else:
            self.lbl_conf.config(text="")
        if ref is not None:
            lat, lon = xy_para_gps(x0, y0, *ref)
            self.coord_texto = f"{lat:.6f}, {lon:.6f}"
            self.lbl_res.config(text=f"Latitude   {fmt_lat(lat)}\nLongitude  {fmt_lon(lon)}")
            self.b_mapa.config(state="normal")
            self._url = f"https://maps.google.com/?q={lat:.6f},{lon:.6f}"
        else:
            self.coord_texto = f"X0 = {x0:.2f} m; Y0 = {y0:.2f} m"
            self.lbl_res.config(text=f"X0 = {x0:.2f} m\nY0 = {y0:.2f} m")
            self.b_mapa.config(state="disabled")
        self.b_copiar.config(state="normal")
        self.b_calc.config(state="normal")

        total = sum(c.demanda_kva for c in cargas)
        calc = total * p["simult"] * (1 + p["margem"])
        self.lbl_pot.config(
            text=f"Demanda instalada {total:.2f} kVA  ×  simultaneidade {p['simult']:g}  ×  folga "
                 f"{p['margem'] * 100:g}%  =  {calc:.2f} kVA\n"
                 f"Transformador comercial recomendado:  {potencia_comercial(calc):g} kVA")

        self.tr.delete(*self.tr.get_children())
        custo_total, avisos = 0.0, []
        for r in ramais:
            ruim = (not r.atende) or r.queda_acum_pct > p["limite"]
            self.tr.insert("", "end", tags=("ruim",) if ruim else (), values=(
                f"{r.origem} → {r.destino}", f"{r.comprimento_m:.1f}", f"{r.demanda_kva:.2f}",
                f"{r.corrente_a:.2f}", r.bitola, f"{r.queda_v:.2f} V ({r.queda_pct:.1f}%)",
                f"{r.queda_acum_pct:.2f}%", f"R$ {r.custo:.2f}" if r.custo is not None else "n/d"))
            if r.custo is not None:
                custo_total += r.custo
            if not r.atende:
                avisos.append(f"• {r.origem}: nem a maior bitola da tabela atende (corrente alta ou ramal longo). "
                              "Use mais de um condutor ou reveja o layout.")
            elif r.queda_acum_pct > p["limite"]:
                avisos.append(f"• {r.origem}: a queda total até o trafo ({r.queda_acum_pct:.2f}%) passa do "
                              f"limite de {p['limite']:g}%.")
        self.lbl_aviso.config(text="\n".join(avisos))
        nota = f"Custo estimado dos condutores: R$ {custo_total:.2f}"
        if any(r.custo is None for r in ramais):
            nota += "   (n/d = bitola sem preço na Tabela 4.5, vai até 397,5 MCM; fora do total)"
        self.lbl_nota.config(text=nota)

    def _limpar_resultado(self):
        self.ultimo = None
        self.lbl_res.config(text="Preencha os pontos e clique em CALCULAR.")
        self.lbl_pot.config(text="")
        self.lbl_aviso.config(text="")
        self.lbl_nota.config(text="")
        self.lbl_conf.config(text="")
        self.tr.delete(*self.tr.get_children())
        self.b_copiar.config(state="disabled")
        self.b_mapa.config(state="disabled")
        self.b_calc.config(state="disabled")

    def ver_calculos(self):
        if not self.ultimo:
            messagebox.showinfo("Ver cálculos", "Clique em CALCULAR primeiro.")
            return
        if getattr(self, "_janela_calc", None) is not None and self._janela_calc.winfo_exists():
            self._janela_calc.destroy()
        self._janela_calc = MemoriaCalculo(self, gerar_memoria(self.ultimo, self.cargas_raw, self.esperado))

    def copiar(self):
        self.clipboard_clear()
        self.clipboard_append(self.coord_texto)

    def abrir_mapa(self):
        webbrowser.open(self._url)

    # ------------------------------------------------------------ mapa
    def desenhar(self):
        cv = self.canvas
        cv.delete("all")
        w, h = cv.winfo_width(), cv.winfo_height()
        if w < 50 or h < 50:
            return
        if self.ultimo:
            cargas, trafo = self.ultimo["cargas"], self.ultimo["trafo"]
        else:
            try:
                cargas, _ = self._montar_cargas()
            except ValueError:
                cargas = []
            trafo = None
        if not cargas:
            cv.create_text(w / 2, h / 2, fill=CINZA, font=FONTE,
                           text="Os pontos aparecem aqui conforme você os adiciona.")
            return

        pts = [(c.x, c.y) for c in cargas] + ([trafo] if trafo else [])
        minx, maxx = min(p[0] for p in pts), max(p[0] for p in pts)
        miny, maxy = min(p[1] for p in pts), max(p[1] for p in pts)
        mx, my = 60, 34
        dx, dy = maxx - minx, maxy - miny
        esc = min((w - 2 * mx) / dx if dx > 1e-9 else float("inf"),
                  (h - 2 * my) / dy if dy > 1e-9 else float("inf"))
        if esc == float("inf") or esc <= 0:
            esc = 1.0
        ox = (w - dx * esc) / 2
        oy = (h + dy * esc) / 2

        def pos(x, y):
            return ox + (x - minx) * esc, oy - (y - miny) * esc

        por_nome = {c.nome: c for c in cargas}
        for c in cargas:
            if c.alimenta is not None and c.alimenta in por_nome:
                d = por_nome[c.alimenta]
                destino = (d.x, d.y)
            elif trafo:
                destino = trafo
            else:
                continue
            x1, y1 = pos(c.x, c.y)
            x2, y2 = pos(*destino)
            cv.create_line(x1, y1, x2, y2, fill="#9aa7b5", width=2, dash=(5, 3))

        maxd = max(c.demanda_kva for c in cargas)
        formas = []   # (x, y, raio, texto, cor, fonte), na ordem de prioridade do rotulo
        if trafo:
            x, y = pos(*trafo)
            cv.create_rectangle(x - 9, y - 9, x + 9, y + 9, fill=VERMELHO, outline="#7b241c", width=2)
            formas.append((x, y, 9, "TRAFO", VERMELHO, ("Segoe UI", 9, "bold")))
        for c in sorted(cargas, key=lambda c: -c.demanda_kva):
            x, y = pos(c.x, c.y)
            r = max(6.0, 17 * math.sqrt(c.demanda_kva / maxd))   # area proporcional a demanda (minimo 6 px)
            cv.create_oval(x - r, y - r, x + r, y + r, fill="#5b9bd5", outline=AZUL_ESC, width=2)
            formas.append((x, y, r, f"{c.nome} ({c.demanda_kva:g} kVA)", "#2c3e50", ("Segoe UI", 9)))

        colocar_rotulos(cv, formas, w, h)

        # barra de escala
        alvo = 90 / esc
        pot = 10 ** math.floor(math.log10(alvo))          # sempre <= alvo
        passo = max(m * pot for m in (1, 2, 5) if m * pot <= alvo)
        comp = passo * esc
        cv.create_line(12, h - 14, 12 + comp, h - 14, fill=CINZA, width=2)
        cv.create_text(12 + comp / 2, h - 24, text=f"{passo:g} m", fill=CINZA, font=("Segoe UI", 8))

    def abrir_mapa_grande(self, _e=None):
        if self.ultimo:
            u = self.ultimo
            cargas, trafo, ref, ramais = u["cargas"], u["trafo"], u["ref"], u["ramais"]
        else:
            try:
                cargas, ref = self._montar_cargas()
            except ValueError:
                cargas, ref = [], None
            trafo, ramais = None, None
        if not cargas:
            messagebox.showinfo("Mapa ampliado", "Adicione pelo menos um ponto de consumo para ver o mapa.")
            return
        if self._mapa_grande is not None and self._mapa_grande.winfo_exists():
            self._mapa_grande.destroy()
        self._mapa_grande = MapaGrande(self, cargas, trafo, ref, ramais)

    # ------------------------------------------------------------ janelas
    def mostrar_validacao(self):
        win = tk.Toplevel(self)
        win.title("Validação com a dissertação")
        win.configure(bg=BG)
        win.geometry("640x380")
        tree = ttk.Treeview(win, columns=("c", "p", "d", "ok"), show="headings", height=12)
        for c, t, w, a in [("c", "Cálculo", 330, "w"), ("p", "Programa", 100, "center"),
                           ("d", "Dissertação", 100, "center"), ("ok", "", 50, "center")]:
            tree.heading(c, text=t)
            tree.column(c, width=w, anchor=a)
        tree.tag_configure("erro", foreground=VERMELHO)
        resultados = validar_exemplos()
        for n, o, e, ok in resultados:
            tree.insert("", "end", values=(n, o, e, "OK" if ok else "ERRO"), tags=() if ok else ("erro",))
        tree.pack(fill="both", expand=True, padx=10, pady=10)
        tudo = all(r[3] for r in resultados)
        tk.Label(win, bg=BG, fg=VERDE if tudo else VERMELHO, font=FONTE_B,
                 text="Todos os resultados batem com a dissertação." if tudo else "Há divergências!").pack(pady=(0, 10))

    def mostrar_ajuda(self):
        messagebox.showinfo("Como usar", (
            "1. Escolha como vai informar as posições: GPS (latitude/longitude, tiradas do "
            "celular no local) ou metros (X/Y).\n\n"
            "2. Cadastre cada ponto de consumo: nome, posição, demanda em kVA, tipo de circuito e "
            "fator de potência. Em 'Ramal segue para', escolha 'trafo' ou outra carga, se o fio "
            "dela passa por essa outra carga antes de chegar ao transformador (a demanda é acumulada).\n\n"
            "3. Ajuste os parâmetros, se quiser, e clique em CALCULAR.\n\n"
            "Dica: use o menu Exemplos para ver o programa funcionando."))


# =========================================================================
# MAPA AMPLIADO
# =========================================================================
def _passo_bonito(alvo):
    """Maior valor 1, 2 ou 5 x 10^n que nao passa de 'alvo' (para a grade e a escala)."""
    if alvo <= 0:
        return 1.0
    pot = 10 ** math.floor(math.log10(alvo))
    return max(m * pot for m in (1, 2, 5) if m * pot <= alvo)


def colocar_rotulos(cv, formas, w, h, extras=()):
    """Posiciona cada rotulo ao redor do seu ponto, sem sobrepor outros rotulos nem circulos.
    formas: lista de (x, y, raio, texto, cor, fonte), na ordem de prioridade.
    extras: retangulos (x0, y0, x1, y1) que os rotulos tambem devem evitar."""
    ocupados = [(x - r - 1, y - r - 1, x + r + 1, y + r + 1) for x, y, r, *_ in formas] + list(extras)

    def livre(b):
        return (b[0] >= 2 and b[1] >= 2 and b[2] <= w - 2 and b[3] <= h - 2 and
                all(b[2] < o[0] or b[0] > o[2] or b[3] < o[1] or b[1] > o[3] for o in ocupados))

    for x, y, r, txt, cor, fonte in formas:
        d = r + 4
        candidatos = [(0, -d, "s"), (0, d, "n"), (d, 0, "w"), (-d, 0, "e"),
                      (d, -d, "sw"), (-d, -d, "se"), (d, d, "nw"), (-d, d, "ne")]
        escolhido = None
        for dx_, dy_, anc in candidatos:
            t = cv.create_text(x + dx_, y + dy_, text=txt, fill=cor, font=fonte, anchor=anc, justify="center")
            b = cv.bbox(t)
            if livre(b):
                escolhido = b
                break
            cv.delete(t)
        if escolhido is None:           # tudo ocupado: usa a primeira posicao mesmo assim
            dx_, dy_, anc = candidatos[0]
            t = cv.create_text(x + dx_, y + dy_, text=txt, fill=cor, font=fonte, anchor=anc, justify="center")
            escolhido = cv.bbox(t)
        ocupados.append(escolhido)


class MapaGrande(tk.Toplevel):
    """Janela ampliada: grade com escala nos eixos, zoom (roda do mouse), arrastar,
    coordenadas do mouse, distancias dos ramais e coordenadas de cada ponto."""

    def __init__(self, app, cargas, trafo, ref, ramais):
        super().__init__(app)
        self.title("Mapa ampliado - Localização ótima do transformador")
        self.configure(bg=BG)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w, h = min(1150, sw - 60), min(780, sh - 90)
        self.geometry(f"{w}x{h}+{max(0, (sw - w) // 2)}+{max(0, (sh - h) // 2 - 20)}")
        self.minsize(640, 420)

        self.cargas, self.trafo, self.ref = cargas, trafo, ref
        self.comp = {r.origem: r.comprimento_m for r in (ramais or [])}
        self.por_nome = {c.nome: c for c in cargas}
        self.maxd = max(c.demanda_kva for c in cargas)
        self.esc, self.ox, self.oy = 1.0, 0.0, 0.0     # pixels por metro e origem na tela
        self._ajustado = False
        self._arraste = None

        barra = ttk.Frame(self)
        barra.pack(fill="x", padx=10, pady=(8, 4))
        ttk.Button(barra, text="Ajustar à janela", command=self.ajustar).pack(side="left")
        ttk.Button(barra, text="Aproximar +", command=lambda: self.zoom(1.5)).pack(side="left", padx=4)
        ttk.Button(barra, text="Afastar −", command=lambda: self.zoom(1 / 1.5)).pack(side="left")
        self.v_grade = tk.BooleanVar(value=True)
        self.v_dist = tk.BooleanVar(value=True)
        self.v_coord = tk.BooleanVar(value=True)
        for txt, var in [("Grade", self.v_grade), ("Distâncias", self.v_dist), ("Coordenadas", self.v_coord)]:
            ttk.Checkbutton(barra, text=txt, variable=var, command=self.desenhar).pack(side="left", padx=(12, 0))
        ttk.Label(barra, text="Roda do mouse: zoom   ·   Arrastar: mover   ·   Esc: fechar",
                  foreground=CINZA).pack(side="right")

        self.cv = tk.Canvas(self, bg="white", highlightthickness=1, highlightbackground="#c9d1db",
                            cursor="crosshair")
        self.cv.pack(fill="both", expand=True, padx=10)
        self.v_status = tk.StringVar(value="Passe o mouse sobre o mapa para ver as coordenadas.")
        tk.Label(self, textvariable=self.v_status, bg=BG, fg="#2c3e50", font=("Consolas", 10),
                 anchor="w").pack(fill="x", padx=10, pady=(4, 8))

        self.cv.bind("<Configure>", self._ao_redimensionar)
        self.cv.bind("<Motion>", self._mover)
        self.cv.bind("<ButtonPress-1>", lambda e: setattr(self, "_arraste", (e.x, e.y)))
        self.cv.bind("<B1-Motion>", self._arrastar)
        self.cv.bind("<ButtonRelease-1>", lambda e: setattr(self, "_arraste", None))
        self.cv.bind("<MouseWheel>", self._roda)
        self.cv.bind("<Button-4>", self._roda)       # Linux
        self.cv.bind("<Button-5>", self._roda)
        self.bind("<Escape>", lambda e: self.destroy())
        for tecla, f in [("<plus>", 1.5), ("<KP_Add>", 1.5), ("<minus>", 1 / 1.5), ("<KP_Subtract>", 1 / 1.5)]:
            self.bind(tecla, lambda e, f=f: self.zoom(f))
        self.bind("<Key-0>", lambda e: self.ajustar())
        self.focus_set()

    # ------------------------------------------------ transformacao tela <-> metros
    def pos(self, x, y):
        return self.ox + x * self.esc, self.oy - y * self.esc

    def inv(self, px, py):
        return (px - self.ox) / self.esc, (self.oy - py) / self.esc

    def ajustar(self):
        w, h = self.cv.winfo_width(), self.cv.winfo_height()
        if w < 50 or h < 50:
            return
        pts = [(c.x, c.y) for c in self.cargas] + ([self.trafo] if self.trafo else [])
        minx, maxx = min(p[0] for p in pts), max(p[0] for p in pts)
        miny, maxy = min(p[1] for p in pts), max(p[1] for p in pts)
        dx, dy = maxx - minx, maxy - miny
        cand = []
        if dx > 1e-9:
            cand.append((w - 220) / dx)
        if dy > 1e-9:
            cand.append((h - 160) / dy)
        self.esc = max(min(cand), 1e-6) if cand else 5.0
        cx, cy = (minx + maxx) / 2, (miny + maxy) / 2
        self.ox = w / 2 - cx * self.esc
        self.oy = h / 2 + cy * self.esc
        self._ajustado = True
        self.desenhar()

    def zoom(self, f, px=None, py=None):
        w, h = self.cv.winfo_width(), self.cv.winfo_height()
        if px is None:
            px, py = w / 2, h / 2
        wx, wy = self.inv(px, py)
        self.esc = min(max(self.esc * f, 1e-4), 1e7)
        self.ox = px - wx * self.esc
        self.oy = py + wy * self.esc
        self.desenhar()

    def _roda(self, e):
        subir = e.num == 4 or getattr(e, "delta", 0) > 0
        self.zoom(1.25 if subir else 1 / 1.25, e.x, e.y)

    def _arrastar(self, e):
        if self._arraste:
            self.ox += e.x - self._arraste[0]
            self.oy += e.y - self._arraste[1]
            self._arraste = (e.x, e.y)
            self.desenhar()

    def _ao_redimensionar(self, _e):
        if not self._ajustado:
            self.ajustar()
        else:
            self.desenhar()

    def _mover(self, e):
        wx, wy = self.inv(e.x, e.y)
        if self.ref:
            lat, lon = xy_para_gps(wx, wy, *self.ref)
            txt = (f"Lat {fmt_lat(lat, 7)}   Lon {fmt_lon(lon, 7)}   "
                   f"(x = {wx:.2f} m, y = {wy:.2f} m a partir de {self.cargas[0].nome})")
        else:
            txt = f"X = {wx:.3f} m   Y = {wy:.3f} m"
        melhor = None
        for c in self.cargas:
            px, py = self.pos(c.x, c.y)
            d = math.hypot(px - e.x, py - e.y)
            if d <= 16 and (melhor is None or d < melhor[0]):
                melhor = (d, c)
        if melhor:
            c = melhor[1]
            txt += f"   |   {c.nome}: {c.demanda_kva:g} kVA, ramal segue para {c.alimenta or 'trafo'}"
        self.v_status.set(txt)

    # ------------------------------------------------ desenho
    def _coord(self, x, y):
        if self.ref:
            lat, lon = xy_para_gps(x, y, *self.ref)
            return f"{fmt_lat(lat, 5)}, {fmt_lon(lon, 5)}"
        return f"({x:.2f}; {y:.2f})"

    def _raio(self, c):
        return max(6.0, 21 * math.sqrt(c.demanda_kva / self.maxd))   # area proporcional a demanda (minimo 6 px)

    def desenhar(self):
        cv = self.cv
        cv.delete("all")
        w, h = cv.winfo_width(), cv.winfo_height()
        if w < 50 or h < 50:
            return
        fonte_pequena = ("Segoe UI", 8)

        # grade e escala nos eixos
        if self.v_grade.get():
            passo = _passo_bonito(90 / self.esc)
            xmin, ymin = self.inv(0, h)
            xmax, ymax = self.inv(w, 0)
            i = math.floor(xmin / passo)
            while i * passo <= xmax:
                v = round(i * passo, 9)
                sx, _ = self.pos(v, 0)
                cv.create_line(sx, 0, sx, h, fill="#b8c2cf" if v == 0 else "#e6ebf1")
                cv.create_text(sx + 3, h - 4, text=f"{v:.10g}", anchor="sw", fill=CINZA, font=fonte_pequena)
                i += 1
            j = math.floor(ymin / passo)
            while j * passo <= ymax:
                v = round(j * passo, 9)
                _, sy = self.pos(0, v)
                cv.create_line(0, sy, w, sy, fill="#b8c2cf" if v == 0 else "#e6ebf1")
                cv.create_text(4, sy - 2, text=f"{v:.10g}", anchor="sw", fill=CINZA, font=fonte_pequena)
                j += 1
        eixos = ("Eixos X (leste) e Y (norte) em metros, a partir de " + self.cargas[0].nome
                 if self.ref else "Eixos X e Y em metros")
        cv.create_text(8, 8, text=eixos, anchor="nw", fill=CINZA, font=("Segoe UI", 9))

        # ramais (com seta indicando para onde segue)
        etiquetas = []
        for c in self.cargas:
            if c.alimenta is not None and c.alimenta in self.por_nome:
                d = self.por_nome[c.alimenta]
                destino, rd = (d.x, d.y), self._raio(d)
            elif self.trafo:
                destino, rd = self.trafo, 12
            else:
                continue
            x1, y1 = self.pos(c.x, c.y)
            x2, y2 = self.pos(*destino)
            L = math.hypot(x2 - x1, y2 - y1)
            if L > rd + self._raio(c) + 8:
                ux, uy = (x2 - x1) / L, (y2 - y1) / L
                cv.create_line(x1, y1, x2 - ux * (rd + 3), y2 - uy * (rd + 3), fill="#7f8c9a", width=2,
                               arrow="last", arrowshape=(11, 13, 4))
            else:
                cv.create_line(x1, y1, x2, y2, fill="#7f8c9a", width=2)
            if self.v_dist.get() and L > 80:
                metros = self.comp.get(c.nome, math.hypot(c.x - destino[0], c.y - destino[1]))
                etiquetas.append(((x1 + x2) / 2, (y1 + y2) / 2, f"{metros:.2f} m"))

        # pontos
        formas = []
        visivel = lambda x, y: -60 < x < w + 60 and -60 < y < h + 60
        if self.trafo:
            x, y = self.pos(*self.trafo)
            cv.create_rectangle(x - 11, y - 11, x + 11, y + 11, fill=VERMELHO, outline="#7b241c", width=2)
            if visivel(x, y):
                txt = "TRAFO" + (f"\n{self._coord(*self.trafo)}" if self.v_coord.get() else "")
                formas.append((x, y, 11, txt, VERMELHO, ("Segoe UI", 9, "bold")))
        for c in sorted(self.cargas, key=lambda c: -c.demanda_kva):
            x, y = self.pos(c.x, c.y)
            r = self._raio(c)
            cv.create_oval(x - r, y - r, x + r, y + r, fill="#5b9bd5", outline=AZUL_ESC, width=2)
            if visivel(x, y):
                txt = f"{c.nome} · {c.demanda_kva:g} kVA" + (f"\n{self._coord(c.x, c.y)}" if self.v_coord.get() else "")
                formas.append((x, y, r, txt, "#2c3e50", ("Segoe UI", 9)))
        # distancias dos ramais, com fundo branco; os nomes dos pontos desviam delas
        caixas = []
        for mx, my, txt in etiquetas:
            t = cv.create_text(mx, my, text=txt, fill="#34495e", font=("Segoe UI", 9, "bold"))
            b = cv.bbox(t)
            fundo = cv.create_rectangle(b[0] - 2, b[1] - 1, b[2] + 2, b[3] + 1, fill="white", outline="")
            cv.tag_lower(fundo, t)
            caixas.append((b[0] - 3, b[1] - 2, b[2] + 3, b[3] + 2))
        colocar_rotulos(cv, formas, w, h, extras=caixas)

        # barra de escala
        passo = _passo_bonito(110 / self.esc)
        comp = passo * self.esc
        cv.create_line(w - 14 - comp, 22, w - 14, 22, fill="#2c3e50", width=3)
        cv.create_text(w - 14 - comp / 2, 14, text=f"{passo:g} m", fill="#2c3e50", font=("Segoe UI", 9, "bold"))


if __name__ == "__main__":
    try:  # nitidez no Windows com escala de tela > 100%
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    App().mainloop()
