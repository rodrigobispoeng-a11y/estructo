"""P.6h4 [validação]: a mesma cortina lançada no Estructo e digitada no MuroCalc (projeto inicial do app,
`trocar_tipologia` para CORTINA sem pré-dimensionamento, os mesmos dados de solo e cortina, o resto nos padrões do app).

Uso: python tools/comparar_cortina_murocalc.py <pasta do repositório murocalc> <saída.json>
Imprime, por caso e trecho, os valores dos dois e as entradas do trecho que diferem; os números do MuroCalc são os
oráculos de `tests/test_cortina_p6h4.py`. O MuroCalc só é lido (nunca editado).
"""
import copy
import json
import math
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ), sys.argv[1]]
from murocalc import project as MP
from murocalc.secao import trocar_tipologia
from murocalc.cortina import armadura_auto as MAA, verificacao as MV, detalhamento as MD
from estructo.fundacoes.cortinas import dimensionamento as dc
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import cortinas as ct

CASOS = {
 "C1 justaposta D60 H6 (Murthy 20.1)": dict(tipologia="Justaposta", diametro=0.60, espacamento=0.60, altura_escavacao=6.0,
                                         gama=17.0, phi=30.0, coesao=0.0, sobrecarga=0.0, metodo="Rankine"),
 "C2 espaçada D60 s1,20 H4 q10": dict(tipologia="Espaçada", diametro=0.60, espacamento=1.20, altura_escavacao=4.0,
                                   gama=18.0, phi=30.0, coesao=0.0, sobrecarga=10.0, metodo="Rankine"),
 "C3 justaposta D50 H3 c10 q20 Coulomb": dict(tipologia="Justaposta", diametro=0.50, espacamento=0.50, altura_escavacao=3.0,
                                         gama=19.0, phi=28.0, coesao=10.0, sobrecarga=20.0, metodo="Coulomb"),
 "C4 espaçada D80 s1,50 H5 φ32": dict(tipologia="Espaçada", diametro=0.80, espacamento=1.50, altura_escavacao=5.0,
                                    gama=18.0, phi=32.0, coesao=5.0, sobrecarga=10.0, metodo="Rankine"),
 "C5 espaçada D70 s1,40 H4,5, dois trechos": dict(tipologia="Espaçada", diametro=0.70, espacamento=1.40, altura_escavacao=4.5,
                                              gama=18.0, phi=30.0, coesao=0.0, sobrecarga=15.0, metodo="Rankine",
                                              pontos=[(0.0, 0.0), (8.0, 0.0), (8.0, 5.0)]),
}

def estructo(d):
    """A cortina lançada no Estructo (largura da viga pela `largura_viga_inicial`, como no lançamento)."""
    pavs = d.get("pavimentos") or [("Fundação", 0.0, 3.0, "Fundação")]
    ed = Edificio("Cortina", "Residencial", pavimentos=[Pavimento(*p) for p in pavs])
    proj = Projeto(edificios=[ed])
    k = dict(d); k["phi"] = math.radians(k["phi"]); k.pop("furo", None); k.pop("pavimentos", None)
    k.pop("fases_app", None)
    linhas = k.pop("linhas", None)
    gsat = k.pop("gama_sat", None)
    c = ct.CortinaEstacas(nome="CE1", id="CE1", pontos=k.pop("pontos", [(0.0, 0.0), (6.0, 0.0)]), integrado=k.pop("integrado", False),
                          largura_viga=ct.largura_viga_inicial(k["diametro"], k.get("diametro_primaria")), **k)
    if gsat is not None:
        c.gama_sat = gsat
    if linhas:                            # P.6h8: as linhas de tirantes lançadas na cortina
        c.linhas_tirante = [ct.LinhaTirante(**dict(l, alpha=math.radians(l["alpha"]), A_s=l["A_s"] * 1e-6,
                                                    E_s=l["E_s"] * 1000.0)) for l in linhas]
    ed.pavimentos[-1 if d.get("pavimentos") else 0].cortinas.append(c)
    if d.get("furo"):                     # P.6h6: a sondagem lançada na planta
        from estructo.modelo.sondagens import CamadaSolo, Sondagem
        f = d["furo"]
        ed.pavimentos[0].sondagens.append(Sondagem(
            nome=f["name"], x=f["x"], y=f["y"], nspt=[(z, n) for z, n in f["nspt"]],
            camadas=[CamadaSolo(a["top"], a["bottom"], a["description"], a["type"]) for a in f["layers"]],
            nivel_agua=f["water_depth"], seco=f["dry"]))
    r = dc.dimensionar_cortina(ed, c, proj)
    assert r.erro is None, r.erro
    return r

def murocalc(d, r_est):
    """O engenheiro no MuroCalc: projeto inicial, alinhamento da cortina, trecho → CORTINA (pré-dimensionamento desligado,
    os campos digitados), solo e cortina com os mesmos dados; resto nos padrões do app."""
    pts = d.get("pontos", [(0.0, 0.0), (6.0, 0.0)])
    p = MP.projeto_inicial()
    base = p["segments"][0]
    p["alignment"] = dict(vertices=[dict(x=x, y=y) for x, y in pts], closed=False)
    segs = []
    H = d["altura_escavacao"]
    for i in range(len(pts) - 1):
        s = copy.deepcopy(base); s["name"] = f"T{i+1}"
        trocar_tipologia(s, "CORTINA", predimensionar_cortina=False)
        s["base_level"] = -H
        s["section"]["wall_height"] = H
        s["soil"].update(h_soil=H, gamma=d["gama"], phi=d["phi"], c=d["coesao"], q=d["sobrecarga"], beta=0.0,
                         water_level=None, layers=[])
        if d.get("nivel_agua") is not None:
            s["soil"]["gamma_sat"] = d["gama_sat"]
            s["cortina"]["na_contido"] = d["nivel_agua"]
        s["criteria"]["method"] = d["metodo"]
        c = s["cortina"]
        c.update(tipo={"Espaçada": "ESPACADA", "Justaposta": "JUSTAPOSTA", "Secante": "SECANTE"}[d["tipologia"]],
                 D=d["diametro"], D_primaria=d.get("diametro_primaria"),
                 s=d["espacamento"], H=H)
        c["viga"].update(b=round(max(d["diametro"], d.get("diametro_primaria") or 0.0) + 0.20, 9))
        if d.get("furo"):                 # P.6h6: a importação do laudo do app (item 8.57, `sondagem_projeto`)
            from murocalc import sondagem_projeto as SP
            f = {a: d["furo"][a] for a in ("name", "nspt", "layers", "water_depth", "dry", "source")}
            linhas, av = SP.propor(f, SP.camadas_iniciais(f), topo_em=0.0)
            for lin in linhas:            # o engenheiro digita, nas argilas, os parâmetros do empuxo (D-683)
                if lin["phi"] is None:
                    lin.update(gamma=d["gama"], gamma_sat=d["gama_sat"], phi=d["phi"], c=d["coesao"], E=None)
            s["soil"]["gamma_sat"] = d["gama_sat"]
            z_na, _ = SP.na_proposto(f)
            SP.aplicar(s, linhas, copy.deepcopy(linhas), f, z_na, 0.0)
        c["armadura"]["automatica"] = True
        if d.get("fases_app"):            # P.6h7: as fases digitadas na aba Fases do app (item 8.37)
            c["fases"] = copy.deepcopy(d["fases_app"])
        if d.get("linhas"):               # P.6h8: a tabela de linhas de tirantes e o botão «Gerar» da aba Fases
            from murocalc.cortina import tirantes as MT
            c["linhas_tirante"] = [dict(l, carater={"Provisório": "provisoria", "Permanente": "permanente"}[l["carater"]],
                                        fixacao=l["fixacao"].lower()) for l in d["linhas"]]
            c["fases"] = MT.gerar_fases(s)
            if d.get("fases_app"):        # P.6h8b: a aba Fases editada depois do «Gerar» (final com as lajes)
                c["fases"] = copy.deepcopy(d["fases_app"])
        segs.append(s)
    p["segments"] = segs
    p = MP.validate(p)
    p = MAA.aplicar_automatica(p)
    out = []
    for i in range(len(segs)):
        a = MV.analisar_cortina(p, i)
        a["resumo"]["status"] = a["resumo"].get("status")
        out.append((a["resumo"], p["segments"][i]["cortina"]["armadura"], p))
    return out

CASOS["C6 justaposta D60 H5 com NA a −2,00"] = dict(tipologia="Justaposta", diametro=0.60, espacamento=0.60,
    altura_escavacao=5.0, gama=18.0, phi=30.0, coesao=0.0, sobrecarga=10.0, metodo="Rankine", nivel_agua=-2.0,
    gama_sat=20.0)

CASOS["C7 secante D60/Dp60 s0,45 H4 q10"] = dict(tipologia="Secante", diametro=0.60, espacamento=0.45,
    altura_escavacao=4.0, gama=18.0, phi=30.0, coesao=0.0, sobrecarga=10.0, metodo="Rankine")
CASOS["C8 secante D60/Dp80 s0,60 H5"] = dict(tipologia="Secante", diametro=0.60, diametro_primaria=0.80,
    espacamento=0.60, altura_escavacao=5.0, gama=18.0, phi=30.0, coesao=0.0, sobrecarga=10.0, metodo="Rankine")

CASOS["C9 justaposta D60 H4 q10 com a sondagem SP-01"] = dict(tipologia="Justaposta", diametro=0.60, espacamento=0.60,
    altura_escavacao=4.0, gama=18.0, phi=30.0, coesao=0.0, sobrecarga=10.0, metodo="Rankine", gama_sat=20.0,
    furo=dict(name="SP-01", x=3.0, y=2.0, source="",
              nspt=[[1, 6], [2, 8], [3, 10], [4, 5], [5, 5], [6, 5]] + [[z, 20] for z in range(7, 21)],
              layers=[dict(top=0.0, bottom=4.0, description="AREIA FINA", type="Areia"),
                      dict(top=4.0, bottom=7.0, description="ARGILA MOLE", type="Argila"),
                      dict(top=7.0, bottom=21.0, description="AREIA COMPACTA", type="Areia")],
              water_depth=3.0, dry=False))

# P.6h7 (D-684): térreo na cota 0 (topo), subsolo 1 a −3,00, subsolo 2 no fundo (−6,00, não trava); no app, a aba Fases
# com «Escavação em balanço» (ativo) e a final com lajes rígidas a 0 e 3,00 m (repouso)
CASOS["C10 justaposta D60 H6 q10 travada pelas lajes (0 e 3,00 m)"] = dict(tipologia="Justaposta", diametro=0.60,
    espacamento=0.60, altura_escavacao=6.0, gama=18.0, phi=30.0, coesao=0.0, sobrecarga=10.0, metodo="Rankine",
    integrado=True, pavimentos=[("Fundação", -7.0, 1.0, "Fundação"), ("Subsolo 02", -6.0, 2.94, "Subsolo"),
                                ("Subsolo 01", -3.0, 3.0, "Subsolo"), ("Térreo", 0.0, 3.0, "Térreo")],
    fases_app=[dict(nome="Escavação em balanço", final=False, apoios=[], tipo_empuxo="ativo"),
               dict(nome="Travada pelas lajes", final=True, tipo_empuxo="repouso",
                    apoios=[dict(cota=0.0, tipo="laje"), dict(cota=3.0, tipo="laje")])])

# P.6h8 (D-686): duas linhas de tirantes a 2,00 e 5,00 m com a linha nova do app (α 15°, s_t 2,50, livre 8, bulbo 6,
# D_b 0,15, A_s 804 mm², E 205 GPa, f_yk 1050 MPa, P0 200 kN, provisório, rosca) e q_s 150 kPa; fases pelo «Gerar» do app
_LINHA = dict(alpha=15.0, s_t=2.5, L_l=8.0, L_b=6.0, D_b=0.15, q_s=150.0, A_s=804.0, E_s=205.0, f_yk=1050.0, P0=200.0,
              carater="Provisório", fixacao="Rosca")
CASOS["C11 justaposta D60 H8 q10 atirantada (2,00 e 5,00 m)"] = dict(tipologia="Justaposta", diametro=0.60,
    espacamento=0.60, altura_escavacao=8.0, gama=18.0, phi=30.0, coesao=0.0, sobrecarga=10.0, metodo="Rankine",
    linhas=[dict(_LINHA, z=2.0), dict(_LINHA, z=5.0)])

# P.6h8b (D-688): as linhas de C11, a de 5,00 m permanente, e as lajes do Térreo (0), Subsolo 01 (3,00) e Subsolo 02
# (6,00); o Subsolo 03 no fundo (8,00) não trava. No app: «Gerar» e a aba Fases editada à mão: a «Final» do gerador
# vira a escavação até 8,00 m com as duas linhas, e a final tem as três lajes rígidas e só a linha permanente (2),
# empuxo em repouso
CASOS["C12 justaposta D60 H8 q10 atirantada e travada pelas lajes"] = dict(tipologia="Justaposta", diametro=0.60,
    espacamento=0.60, altura_escavacao=8.0, gama=18.0, phi=30.0, coesao=0.0, sobrecarga=10.0, metodo="Rankine",
    integrado=True, linhas=[dict(_LINHA, z=2.0), dict(_LINHA, z=5.0, carater="Permanente")],
    pavimentos=[("Fundação", -9.0, 1.0, "Fundação"), ("Subsolo 03", -8.0, 2.94, "Subsolo"),
                ("Subsolo 02", -6.0, 2.0, "Subsolo"), ("Subsolo 01", -3.0, 3.0, "Subsolo"), ("Térreo", 0.0, 3.0, "Térreo")],
    fases_app=[dict(nome="1: escavação até 2,50 m", final=False, cota_escavacao=2.5, apoios=[]),
               dict(nome="Tirante 1", final=False, cota_escavacao=2.5, apoios=[dict(tipo="tirante", linha=1)]),
               dict(nome="3: escavação até 5,50 m", final=False, cota_escavacao=5.5,
                    apoios=[dict(tipo="tirante", linha=1)]),
               dict(nome="Tirante 2", final=False, cota_escavacao=5.5,
                    apoios=[dict(tipo="tirante", linha=1), dict(tipo="tirante", linha=2)]),
               dict(nome="5: escavação até 8,00 m", final=False, cota_escavacao=8.0,
                    apoios=[dict(tipo="tirante", linha=1), dict(tipo="tirante", linha=2)]),
               dict(nome="Travada pelas lajes", final=True, tipo_empuxo="repouso",
                    apoios=[dict(cota=0.0, tipo="laje"), dict(cota=3.0, tipo="laje"), dict(cota=6.0, tipo="laje"),
                            dict(tipo="tirante", linha=2)])])

CHAVES = ["n_estacas", "n_armadas", "s", "ficha", "comprimento", "Md", "Vd", "Mk", "Vk", "desloc_topo", "delta_topo", "z_pe"]

def resumo(res, arm):
    v = {k: res.get(k) for k in CHAVES if k in res}
    dz = res.get("deslocamento") or {}
    v["desloc_topo"] = dz.get("delta"); v["desloc_estado"] = dz.get("estado"); v["status"] = res.get("status")
    v["armadura"] = f"{arm['n']} ø{arm['diameter']:g} + espiral ø{arm['espiral']['diameter']:g} c/{arm['espiral']['passo']*100:g}"
    return v

def diferencas_de_entrada(pe, pm):
    """Chaves do trecho que diferem entre o projeto que o Estructo monta e o digitado no MuroCalc."""
    dif = []
    def rec(a, b, cam):
        if isinstance(a, dict) and isinstance(b, dict):
            for k in sorted(set(a) | set(b)):
                rec(a.get(k), b.get(k), cam + [str(k)])
        elif isinstance(a, float) or isinstance(b, float):
            try:
                if abs(float(a) - float(b)) > 1e-9: dif.append((".".join(cam), a, b))
            except TypeError:
                dif.append((".".join(cam), a, b))
        elif a != b:
            dif.append((".".join(cam), a, b))
    rec(pe, pm, [])
    return dif

saida = {}
for nome, d in CASOS.items():
    r = estructo(d)
    m = murocalc(d, r)
    linhas = []
    for t, (res_m, arm_m, pm) in zip(r.trechos, m):
        ve = resumo(t.analise["resumo"], t.armadura)
        vm = resumo(res_m, arm_m)
        linhas.append(dict(trecho=t.nome, estructo=ve, murocalc=vm))
    i0 = 0
    dif = diferencas_de_entrada(r.projeto_app["segments"][i0], m[0][2]["segments"][i0])
    dif = [x for x in dif if not x[0].startswith(("section.", "reinforcement.", "foundation", "armadura_auto", "drainage"))]
    saida[nome] = dict(trechos=linhas, entradas_diferentes=[list(map(str, x)) for x in dif])
json.dump(saida, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
for nome, v in saida.items():
    print("==", nome)
    for l in v["trechos"]:
        for k in l["estructo"]:
            a, b = l["estructo"][k], l["murocalc"].get(k)
            ok = (a == b) if not isinstance(a, float) else (b is not None and abs(a - b) <= 1e-6 * max(1, abs(a)))
            print(f"  {l['trecho']} {k:12s} E={a!s:40.40s} M={b!s:40.40s} {'ok' if ok else 'DIFERE'}")
    for x in v["entradas_diferentes"]:
        print("  entrada:", x)
