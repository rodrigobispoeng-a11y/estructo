"""AUD no Tekla de verdade (modelo de teste EST-..., Windows): o que a revisão de 26/12/2026 corrigiu no envio.

    python tools/bench/tekla_muda_forma.py [forma] [recorte] [diametro] [gancho] [raios] [--antes PonteTekla.cs] [--deixar]

- forma: um pilar retangular com armaduras vira um de contorno qualquer; as barras têm de ficar todas na peça nova, no lugar delas.
- recorte: viga apoiada em viga, em I e em U, direita e virada de 180°: no Tekla falta a mesa de cima, e a de baixo está inteira. A 5 mm do
  fim do recorte, o canto arredondado da alma está na altura do círculo (MET.28i); no U, na alma, que fica de um lado. O volume de cada
  viga diz se sobrou mesa em outro lugar (MET.28l).
- raios (MET.28l, só quando pedido): o mesmo recorte com raios e folgas até a mesa diferentes, em I e em U, com o arco do Tekla e com o arco em lados retos.
  Não confere: mostra em quais a mesa sai, para achar a causa.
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
# (perfil, giro, raio, em lados retos) na ponta do começo; na do fim o canto vai vivo, porque um corte recusado pode levar os outros da mesma peça.
# O recorte tem 20 mm: a mesa do I começa a 14,8 mm da borda cortada, e a do U, a 15,25 mm.
RAIOS = (*(("U 200 × 75 × 4,75", 0.0, r, False) for r in (0.0, 5.0, 10.0, 14.0, 15.0)), ("U 200 × 75 × 4,75", 0.0, 15.0, True), ("U 200 × 75 × 4,75", math.pi, 10.0, False),
         *(("W 200 × 15,0", 0.0, r, False) for r in (14.0, 14.6, 16.0)), ("W 200 × 15,0", 0.0, 14.6, True))
VOLUME = {"W 200 × 15,0": 9649.9, "U 200 × 75 × 4,75": 7976.9}            # cm³ da viga do `galpao` recortada com o canto vivo, medidos no Tekla em 27/12/2026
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


def galpao(com_ligacoes, barras_=tuple((p, a) for p in ("W 200 × 15,0", "U 200 × 75 × 4,75") for a in (0.0, math.pi))):
    e = tl.edificio(X0, com_ligacoes=False)
    e.pavimentos[1].vigas = e.pavimentos[1].vigas[:2]
    e.barras_metalicas = []
    for k, (perfil, angulo) in enumerate(barras_):
        z, x = 4.0 - pf.perfil(perfil).h / 2000, X0 + 1.0 + 3.9 * k / (len(barras_) - 1)
        e.barras_metalicas.append(bm.BarraMetalica(f"B{k + 1}", id=f"{MEU}B{k + 1}", inicio=(x, 0.0, z), fim=(x, 5.0, z), perfil=perfil, angulo=angulo))
    if com_ligacoes:
        v1, v2 = (v.id for v in e.pavimentos[1].vigas)
        for tipo, pecas, valores in ((lm.BASE, [p.id for p in e.pilares], {}), (lm.TOPO, [v1, e.pilares[0].id], {"diametro": '3/4"'}),
                                     *((lm.SIMPLES, [b.id, v1, v2], {}) for b in e.barras_metalicas)):
            cmd.aplicar(e, lm.lancar(e, gl.candidatas(e, tipo, pecas, valores)))
        tl.renomear(e)
    return e


def almas(b, p):
    """Os x em que a alma pode estar: no I, o meio; no U, um dos lados, conforme o giro."""
    perfil, a, z = pf.perfil(b.perfil), p["minimo"][0], p["maximo"][0]
    return ((a + z) / 2,) if perfil.forma == "I" else (a + perfil.tw / 2, z - perfil.tw / 2)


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
            [(k, r)] = [(k, r) for k, r in enumerate(c.get("raios", ())) if r]
            y, perto = c["contorno"][k][1], min(ys) if c["contorno"][k][1] == max(ys) else max(ys)
            y += 5.0 if perto > y else -5.0
            z = max(float(q.split()[-1]) for x in almas(b, pecas[d["id"]]) if (q := sondar("corta", pecas[d["id"]]["guid"], x, y)))
            sobe = r - math.sqrt(r * r - (r - 5.0) ** 2)
            conferir(f"  {b.perfil}, giro {math.degrees(b.angulo):.0f}°, canto de raio {r:g}: alma até z {z:.1f} ({min(zs) + sobe:.1f})", abs(z - min(zs) - sobe) < 0.5)
        volume = pecas[d["id"]]["volume"] / 1e3
        conferir(f"  {b.perfil}: volume {volume:.1f} cm³ ({VOLUME[b.perfil]}, com o canto vivo)", abs(volume - VOLUME[b.perfil]) < 1.0)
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


def trocar_o_canto(corte, raio, em_lados):
    """O canto de dentro é o primeiro ponto do contorno; o segundo segue a borda da alma, e o último, o fim do recorte."""
    corte.pop("raios", None)
    if not raio:
        return
    if not em_lados:
        corte["raios"] = [raio, 0.0, 0.0, 0.0]
        return
    (x, y, z), resto = corte["contorno"][0], corte["contorno"][1:]
    para = 1.0 if resto[0][1] > y else -1.0
    voltas = [math.pi / 2 * k / 6 for k in range(7)]
    corte["contorno"] = [[x, round(y + para * raio * (1 - math.sin(a)), 3), round(z + raio * (1 - math.cos(a)), 3)] for a in voltas[::-1]] + resto


def raios(catalogo, lido):
    print("RAIOS")
    e = galpao(True, [q[:2] for q in RAIOS])
    envio, simples = edificio_para_tekla(e, catalogo), edificio_para_tekla(e)
    pedidos = []
    for b, (_perfil, _giro, *canto) in zip(e.barras_metalicas, RAIOS, strict=True):
        pontas = (canto, (0.0, False))
        for d in (d for q in (envio, simples) for d in q["pecas"] if d["id"].startswith(b.id + ":")):
            cortes = sorted((c for c in d["cortes"] if c["classe"] == "ContourPlate"), key=lambda c: c["contorno"][0][1])
            for c, (raio, em_lados) in zip(cortes, pontas, strict=True):
                trocar_o_canto(c, raio, em_lados)
        pedidos += [(b, d["id"], c["contorno"], *q) for c, q in zip(cortes, pontas, strict=True)]
    envio.pop("malha")
    dados = casar(envio, simples, lido, True)
    dados["secoes"] = []
    print("envio", ponte.gravar(dados)["avisos"])
    lido = ponte.ler()
    pecas = {p["id"]: p for p in lido["pecas"]}
    for b, ident, contorno, raio, em_lados in pedidos:
        p, perfil, ys = pecas[ident], pf.perfil(b.perfil), [q[1] for q in contorno]
        ponta = p["minimo"][1] if min(ys) < p["minimo"][1] else p["maximo"][1]
        fim = max(ys) if ponta == p["minimo"][1] else min(ys)
        xs = (p["minimo"][0] + 20.0, p["maximo"][0] - 20.0)
        mesa = [sondar("corta", p["guid"], x, (ponta + fim) / 2) for x in xs]
        alma = [sondar("corta", p["guid"], x, fim + (3.0 if ponta > fim else -3.0)) for x in almas(b, p)]
        folga = 20.0 - perfil.tf - raio
        print(f"   {b.perfil}, giro {math.degrees(b.angulo):.0f}°, y {fim:.0f}, raio {raio:g}{' em lados' if em_lados else ''}, folga {folga:.2f}: "
              f"mesa {'SAIU' if all(z and float(z.split()[-1]) < 3981 for z in mesa) else 'FICOU'} {mesa}; alma a 3 mm do fim {alma}; volume {p['volume'] / 1e3:.1f} cm³", flush=True)
    return lido


def sem_identificacao(quando, lido):
    """As peças que o Estructo não reconhece e as que o Tekla não soube medir, para ver se a rodada deixou alguma."""
    for p in lido["pecas"]:
        if not p["id"]:
            print(f"   {quando}, sem identificação: {p['nome']} {p['perfil']} {p['classe']} {p['guid']} {p['minimo']} a {p['maximo']}")
    for a in lido["avisos"]:
        print(f"   {quando}, aviso da leitura: {a}")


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
    sem_identificacao("no fim", depois)
    conferir("o resto do modelo igual", all({p["guid"] for p in depois[k]} == v for k, v in antes.items()))


def main(argumentos):
    casos = [a for a in argumentos if a in (*CASOS, "raios")] or list(CASOS)
    lido = ponte.ler()
    if not str(lido["tekla"].get("modelo", "")).startswith("EST-"):
        sys.exit("abra um modelo de teste (EST-...)")
    if any(q["id"].startswith(MEU) for q in lido["pecas"]):
        sys.exit("o modelo tem sobras de outra rodada (LIG-...)")
    if "--antes" in argumentos:
        ponte.programa.__defaults__ = (Path(argumentos[argumentos.index("--antes") + 1]),)
        casos = ["forma"]
    sem_identificacao("no começo", lido)
    catalogo, antes = ponte.catalogo(), {k: {p["guid"] for p in lido[k]} for k in ("pecas", "parafusos", "soldas", "armaduras")}
    try:
        if "forma" in casos:
            lido = forma(catalogo, lido)
        if set(casos) - {"forma", "raios"}:
            metalica(casos, catalogo, lido)
        if "raios" in casos:
            tirar(antes)
            raios(catalogo, ponte.ler())
    finally:
        if "--deixar" not in argumentos:
            tirar(antes)
    print(f"{sum(certo)} de {len(certo)} conferências certas")
    return 0 if all(certo) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
