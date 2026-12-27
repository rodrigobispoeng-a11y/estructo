"""AUD no Tekla de verdade (modelo de teste EST-..., Windows): o que a revisão de 26/12/2026 corrigiu no envio.

    python tools/bench/tekla_muda_forma.py [forma] [recorte] [diametro] [gancho] [--antes PonteTekla.cs] [--deixar]

- forma: um pilar retangular com armaduras vira um de contorno qualquer; as barras têm de ficar todas na peça nova, no lugar delas.
- recorte: viga apoiada em viga, em I e em U, direita e virada de 180°: no Tekla falta a mesa de cima, e a de baixo está inteira. No I, 5 mm antes do
  fim do recorte, o canto arredondado da alma está na altura do círculo (MET.28i); no U o canto vai vivo (MET.28k).
- diametro: parafuso de 3/4" trocado por M20 no Tekla aparece como mudado.
- gancho: a caixa do chumbador em J no Tekla é a do pino da NBR 6118.

`--antes`: a ponte de outra versão, só no caso da forma, para ver a falha que havia. No fim tira do modelo só o que pôs. Não salva o modelo.
"""
import math
import os
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).parents[2]
sys.path[:0] = [str(RAIZ), str(Path(__file__).parent)]

import tekla_ligacoes as tl                                              # noqa: E402

from estructo.aco.fabricacao import PARAFUSOS                            # noqa: E402
from estructo.bim.exportar_ifc import BarraIFC                           # noqa: E402
from estructo.geometria import ligacoes_metalicas as gl                  # noqa: E402
from estructo.geometria.pecas_de_aco import raio_do_gancho               # noqa: E402
from estructo.modelo import Edificio, Pavimento                          # noqa: E402
from estructo.modelo import barras_metalicas as bm                       # noqa: E402
from estructo.modelo import comandos as cmd                              # noqa: E402
from estructo.modelo import elementos as el                              # noqa: E402
from estructo.modelo import ligacoes_modelo as lm                        # noqa: E402
from estructo.modelo import perfis_metalicos as pf                       # noqa: E402
from estructo.tekla import armaduras as arm                              # noqa: E402
from estructo.tekla import ligacoes as lt                                # noqa: E402
from estructo.tekla import ponte_windows as ponte                        # noqa: E402
from estructo.tekla.casar import casar                                   # noqa: E402
from estructo.tekla.enviar import edificio_para_tekla                    # noqa: E402

MEU, X0 = tl.MEU, 150.0
CASOS = ("forma", "recorte", "diametro", "gancho")
L_ = [(-0.15, -0.30), (0.45, -0.30), (0.45, 0.0), (0.15, 0.0), (0.15, 0.30), (-0.15, 0.30)]      # o retângulo de 30 × 60 com uma aba ao lado
certo = []


def conferir(texto, ok):
    certo.append(bool(ok))
    print("  ", "CERTO " if ok else "ERRADO", texto, flush=True)


def sondar(*argumentos):
    pasta = ponte.pasta_do_tekla()
    r = subprocess.run([str(ponte.programa(pasta, Path(__file__).with_name("tekla_sondar.cs"))), *map(str, argumentos)], check=False, capture_output=True,
                       encoding="utf-8", errors="replace", timeout=60, env={**os.environ, "ESTRUCTO_TEKLA_BIN": str(pasta)})
    if r.returncode:
        raise RuntimeError(f"{argumentos}: {r.stderr.strip()[:800]}")
    return r.stdout.strip()


def pilar(poligono=None):
    f, t = Pavimento("Fundação", 0.0, 0.0, "Fundação", id=MEU + "CF"), Pavimento("Tipo", 3.0, 3.0, "Tipo", id=MEU + "CT")
    e = Edificio(nome="OBRA-1", id=MEU + "CO", pavimentos=[f, t])
    e.pilares = [el.Pilar("PC1", id=MEU + "PC1", x=X0, y=20.0, nasce_pavimento_id=f.id, morre_pavimento_id=t.id,
                          forma="Poligonal" if poligono else el.FORMAS_PILAR[0],
                          lances=[el.LancePilar(t.id, b=0.30, h=0.60, poligono=poligono)])]
    return e


def barras():
    """Quatro barras e 14 estribos, dentro das duas formas."""
    ponto = lambda x, y, z: (X0 + x, 20.0 + y, z)                                                               # noqa: E731
    retas = [BarraIFC(MEU + "PC1", MEU + "CT", "N1", 16.0, (ponto(x, y, 0.05), ponto(x, y, 2.95))) for x in (-0.10, 0.10) for y in (-0.25, 0.25)]
    cantos = ((-0.12, -0.27), (0.12, -0.27), (0.12, 0.27), (-0.12, 0.27), (-0.12, -0.27))
    return retas + [BarraIFC(MEU + "PC1", MEU + "CT", "N2", 6.3, tuple(ponto(x, y, 0.1 + 0.2 * k) for x, y in cantos), uso="estribo", fechada=True) for k in range(14)]


def enviar(e, catalogo, lido, armadas=()):
    envio, simples = edificio_para_tekla(e, catalogo), edificio_para_tekla(e)
    envio.pop("malha")                                                   # a do edifício que está no modelo fica
    dados = casar(envio, simples, lido, True)
    dados["secoes"] = []
    armaduras, avisos = arm.armaduras_para_tekla(armadas, simples, catalogo)
    feito = ponte.gravar({**dados, "armaduras": arm.nas_pecas_do_envio(armaduras, dados)[0]})
    print("envio", {k: feito[k] for k in ("criadas", "atualizadas", "armaduras", "ligacoes")}, avisos + feito["avisos"])
    return envio, feito, ponte.ler()


def forma(catalogo, lido):
    print("FORMA")
    _d, antes, lido = enviar(pilar(), catalogo, lido, barras())
    _d, depois, lido = enviar(pilar(L_), catalogo, lido, barras())
    [velha], [nova] = antes["mapa"].values(), depois["mapa"].values()
    conferir("a peça foi feita de novo, com o aviso", nova != velha and any("mudou de forma" in a for a in depois["avisos"]))
    volume = next(p["volume"] for p in lido["pecas"] if p["guid"] == nova) / 1e9
    conferir(f"volume da peça nova {volume:.4f} m³ (0,27 · 3 = 0,81)", abs(volume - 0.81) < 1e-3)
    na_nova = [r for r in lido["armaduras"] if r["peca"] == nova]
    conferir(f"barras na peça nova: {sum(len(r['barras']) for r in na_nova)} de 18", sum(len(r["barras"]) for r in na_nova) == 18)
    print("   na peça antiga, que fica no modelo até a pessoa apagar:", sum(len(r["barras"]) for r in lido["armaduras"] if r["peca"] == velha))
    # o centro de cada barra, medido no Tekla, contra o enviado
    centro = lambda q: arm.centro_e_comprimento([[1000 * c for c in p] for p in q])[:3]                         # noqa: E731
    la = [arm.centro_e_comprimento(b)[:3] for r in na_nova for b in r["barras"]]
    longe = max((min(math.dist(centro(b.pontos), q) for q in la) for b in barras()), default=0.0) if la else math.inf
    conferir(f"maior afastamento do centro de uma barra: {longe:.1f} mm", longe < 10.0)
    return lido


def galpao(com_ligacoes):
    e = tl.edificio(X0, com_ligacoes=False)
    e.pavimentos[1].vigas = e.pavimentos[1].vigas[:2]
    e.barras_metalicas = []
    for k, (perfil, angulo) in enumerate((p, a) for p in ("W 200 × 15,0", "U 200 × 75 × 4,75") for a in (0.0, math.pi)):
        z, x = 4.0 - pf.perfil(perfil).h / 2000, X0 + 1.0 + 1.3 * k
        e.barras_metalicas.append(bm.BarraMetalica(f"B{k + 1}", id=f"{MEU}B{k + 1}", inicio=(x, 0.0, z), fim=(x, 5.0, z), perfil=perfil, angulo=angulo))
    if com_ligacoes:
        v1, v2 = (v.id for v in e.pavimentos[1].vigas)
        for tipo, pecas, valores in ((lm.BASE, [p.id for p in e.pilares], {}), (lm.TOPO, [v1, e.pilares[0].id], {"diametro": '3/4"'}),
                                     *((lm.SIMPLES, [b.id, v1, v2], {}) for b in e.barras_metalicas)):
            cmd.aplicar(e, lm.lancar(e, gl.candidatas(e, tipo, pecas, valores)))
        tl.renomear(e)
    return e


def metalica(casos, catalogo, lido):
    print("LIGAÇÕES")
    e = galpao(True)
    envio, _feito, lido = enviar(e, catalogo, lido)
    pecas = {p["id"]: p for p in lido["pecas"]}
    for b in e.barras_metalicas if "recorte" in casos else ():
        [d] = [d for d in envio["pecas"] if d["id"].startswith(b.id + ":")]
        cortes = [c for c in d["cortes"] if c["classe"] == "ContourPlate"]
        conferir(f"{b.nome}: {len(cortes)} recorte(s) no envio", cortes)
        baixo = 4000.0 - pf.perfil(b.perfil).h
        for c in cortes:
            xs, ys, zs = zip(*c["contorno"])
            # no meio do comprimento do recorte que cai na barra; ao lado da alma, na mesa
            y = (max(min(ys), pecas[d["id"]]["minimo"][1]) + min(max(ys), pecas[d["id"]]["maximo"][1])) / 2
            x0 = (pecas[d["id"]]["minimo"][0] + pecas[d["id"]]["maximo"][0]) / 2
            for x in (x0 - 20.0, x0 + 20.0):
                z = [float(v) for v in sondar("corta", pecas[d["id"]]["guid"], x, y).split()]
                conferir(f"  {b.perfil}, giro {math.degrees(b.angulo):.0f}°, y {y:.0f}: material em z {z}; mesa de baixo em {baixo:.0f}, recorte de {min(zs):.0f} para cima",
                         z and abs(z[0] - baixo) < 1.0 and z[-1] <= min(zs) + 1.0)
            if pf.perfil(b.perfil).forma == "I":
                [(k, r)] = [(k, r) for k, r in enumerate(c.get("raios", ())) if r]
                y, perto = c["contorno"][k][1], min(ys) if c["contorno"][k][1] == max(ys) else max(ys)
                y += 5.0 if perto > y else -5.0
                z, sobe = float(sondar("corta", pecas[d["id"]]["guid"], x0, y).split()[-1]), r - math.sqrt(r * r - (r - 5.0) ** 2)
                conferir(f"  {b.perfil}, giro {math.degrees(b.angulo):.0f}°, canto de raio {r:.0f}: alma até z {z:.1f} ({min(zs) + sobe:.1f})", abs(z - min(zs) - sobe) < 0.5)
    if "gancho" in casos:
        grupos = [g for g in e.parafusos_metalicos if g.chumbador]
        conferir(f"{len(grupos)} grupos de chumbadores", grupos)
        for g in grupos[:1]:
            d, r = PARAFUSOS[g.diametro][0], raio_do_gancho(g)
            for q in [q for q in envio["pecas"] if q["id"].startswith(g.id + ":")]:
                p = pecas[q["id"]]
                a, b, fundo = p["minimo"], p["maximo"], q["contorno"][1][2] - d / 2
                largura = math.hypot(b[0] - a[0] - d, b[1] - a[1] - d)        # entre os eixos das duas pernas, na planta
                conferir(f"{p['nome']} {p['id'].split(':')[-1]}: pernas a {largura:.1f} mm (2 · {r:.1f}), fundo em z {a[2]:.1f} ({fundo:.1f}), {p['volume'] / 1e3:.0f} cm³",
                         abs(largura - 2 * r) < 2.0 and abs(a[2] - fundo) < 1.0)
    if "diametro" in casos:
        parafuso = next(q for q in lido["parafusos"] if q["id"].startswith(MEU) and abs(q["diametro"] - 19.05) < 0.1)
        conferir("3/4\" como enviado não consta como mudado", not lt.mudou_no_tekla(parafuso))
        print("   troca no Tekla:", sondar("diametro", parafuso["guid"], 20))
        agora = next(q for q in ponte.ler()["parafusos"] if q["guid"] == parafuso["guid"])
        conferir(f"trocado por M20 (lido {agora['diametro']}, {agora.get('norma')}): consta como mudado", abs(agora["diametro"] - 20) < 0.01 and lt.mudou_no_tekla(agora))


def tirar(antes):
    """Tira o que é desta rodada; a peça antiga da que mudou de forma tem a mesma identificação, e sai na volta seguinte."""
    for _vez in range(4):
        lido = ponte.ler()
        if not any(q["id"].startswith(MEU) for q in lido["pecas"]):
            break
        ficam = [q["id"] for q in lido["pecas"] if q["id"] and not q["id"].startswith(MEU)]
        presas = [q["id"] for k in ("parafusos", "soldas") for q in lido[k] if q["id"] and not q["id"].startswith(MEU)]
        ponte.gravar({"formato": "estructo-tekla", "versao": 1, "pecas": [], "manter": ficam, "ligacoes": presas, "apagar_sobras": True})
    depois = ponte.ler()
    conferir("o resto do modelo igual", all({p["guid"] for p in depois[k]} == v for k, v in antes.items()))


def main(argumentos):
    casos = [a for a in argumentos if a in CASOS] or list(CASOS)
    lido = ponte.ler()
    if not str(lido["tekla"].get("modelo", "")).startswith("EST-"):
        sys.exit("abra um modelo de teste (EST-...)")
    if any(q["id"].startswith(MEU) for q in lido["pecas"]):
        sys.exit("o modelo tem sobras de outra rodada (LIG-...)")
    if "--antes" in argumentos:
        ponte.programa.__defaults__ = (Path(argumentos[argumentos.index("--antes") + 1]),)
        casos = ["forma"]
    catalogo, antes = ponte.catalogo(), {k: {p["guid"] for p in lido[k]} for k in ("pecas", "parafusos", "soldas", "armaduras")}
    try:
        if "forma" in casos:
            lido = forma(catalogo, lido)
        if set(casos) - {"forma"}:
            metalica(casos, catalogo, lido)
    finally:
        if "--deixar" not in argumentos:
            tirar(antes)
    print(f"{sum(certo)} de {len(certo)} conferências certas")
    return 0 if all(certo) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
