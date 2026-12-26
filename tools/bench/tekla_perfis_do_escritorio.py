"""BP.2d no Tekla de verdade: envia ao modelo de teste aberto (EST-...) o T, o I de mesas diferentes e a cantoneira de abas desiguais do escritório, cada um
como viga, pilar e barra inclinada; lê de volta e compara com os sólidos do Estructo o volume, a caixa e o centro de gravidade, que diz para que lado
ficaram a mesa e a quina. No fim, tira do modelo só o que pôs.

Com `--nc PASTA`, no modelo vazio EST-TEKLA-NC e em nenhum outro, põe só as três vigas e espera até 10 minutos que a pessoa numere o modelo
(Desenhos e relatórios > Executar numeração > Numerar objetos modificados), porque a API do Tekla não numera; o Tekla grava então os NC delas
em PASTA (`tekla_nc.cs`), comparados aqui com os de `aco/cnc_dstv`. Com `--furos`, só a viga em T, com um furo na alma e outro na mesa: diz que face
o Tekla dá a cada uma (BP.2h).

    python tools/bench/tekla_perfis_do_escritorio.py [--nc PASTA [--furos]] [--deixar]
"""
import math
import os
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).parents[2]
sys.path[:0] = [str(RAIZ)]

from estructo.aco import biblioteca as bb                                # noqa: E402
from estructo.aco import cnc_dstv as nc                                  # noqa: E402
from estructo.aco import cnc_pecas as cp                                 # noqa: E402
from estructo.geometria.solidos import solidos_do_edificio               # noqa: E402
from estructo.geometria.solidos_metalicos import das_vigas               # noqa: E402
from estructo.modelo import Edificio, Pavimento                          # noqa: E402
from estructo.modelo import elementos as el                              # noqa: E402
from estructo.modelo import perfis_metalicos as pf                       # noqa: E402
from estructo.modelo.barras_metalicas import BarraMetalica               # noqa: E402
from estructo.tekla import ponte_windows as ponte                        # noqa: E402
from estructo.tekla.casar import casar                                   # noqa: E402
from estructo.tekla.enviar import edificio_para_tekla                    # noqa: E402
from estructo.tekla.receber import tekla_para_edificio                   # noqa: E402

MEU = "PERF-"
MODELO_NC, ESPERA = "EST-TEKLA-NC", 600                                   # s, para a pessoa numerar o modelo
VAO = 3.0                                                                # m, das vigas
FOLGA, FOLGA_VOLUME = 2.0, 0.02                                          # mm; e a parte do volume, pelos raios que o Tekla não desenha
# (centro no sistema da viga, com o y a partir do meio da altura e o z do da mesa; direção; diâmetro), em mm: na alma, a 60 do fundo; na mesa, a 30 da borda
FUROS_DO_T = (((500.0, 0.0, -40.0), (0.0, 1.0, 0.0), 22.0), ((1000.0, 45.0, 95.0), (0.0, 0.0, 1.0), 22.0))
PERFIS = (bb.PerfilProprio("T 200 x 150 teste", bb.T_SOLDADO, h=200, b=150, tw=6.3, tf=9.5),
          bb.PerfilProprio("IM 400 x 250/150 teste", bb.I_MESAS, h=400, b=250, tf=16, b_inf=150, tf_inf=12.5, tw=8),
          bb.PerfilProprio("L 150 x 90 teste", bb.L_LAMINADO, h=150, b=90, tw=10, tf=10))


def biblioteca() -> None:
    """Os perfis só desta rodada, sem gravar na biblioteca do escritório."""
    b = bb.Biblioteca()
    for p in PERFIS:
        bb.guardar_perfil(b, p)
    bb.usar(b)


def edificio(x0=150.0, y0=30.0):
    base, topo = Pavimento("Fundação", 0.0, 0.0, "Fundação", id=MEU + "Fundação"), Pavimento("Cobertura", 4.0, 4.0, "Cobertura", id=MEU + "Cobertura")
    e = Edificio(nome="OBRA-1", id=MEU + "OBRA", pavimentos=[base, topo])
    for k, p in enumerate(PERFIS, 1):
        y = y0 + 3.0 * k
        e.pilares += [el.Pilar(f"P{k}{letra}", id=f"{MEU}P{k}{letra}", x=x0 + dx, y=y, angulo=giro, nasce_pavimento_id=base.id, morre_pavimento_id=topo.id,
                               lances=[el.LancePilar(topo.id, perfil=p.nome)]) for letra, dx, giro in (("a", 0.0, 0.0), ("b", 1.5, 0.6))]
        topo.vigas.append(el.Viga(f"V{k}", id=f"{MEU}V{k}", perfil=p.nome, pontos=[(x0 + 3.0, y), (x0 + 3.0 + VAO, y)]))
        e.barras_metalicas += [BarraMetalica(f"B{k}{letra}", id=f"{MEU}B{k}{letra}", perfil=p.nome, inicio=(x0 + x1, y, 1.0), fim=(x0 + x1 + 2.0, y + 1.0, z), angulo=giro)
                               for letra, x1, z, giro in (("a", 7.0, 2.5, 0.0), ("b", 10.0, 1.0, math.pi), ("c", 13.0, 2.0, 0.7))]
    return e


def medidas(prismas) -> tuple[float, np.ndarray, np.ndarray, np.ndarray]:
    """Volume (mm³), centro de gravidade e cantos da caixa (mm) dos sólidos do Estructo."""
    volume, momento, pontos = 0.0, np.zeros(3), []
    for p in prismas:
        if getattr(p, "triangulos", ()):
            v = np.array(p.vertices, float)
            a, b, c = (v[[t[k] for t in p.triangulos]] for k in range(3))
            seis = np.einsum("ij,ij->i", a, np.cross(b, c))
            parte, centro = seis.sum() / 6, (seis[:, None] * (a + b + c)).sum(axis=0) / 24
            volume, momento = volume + abs(parte), momento + math.copysign(1.0, parte) * centro
            pontos.append(v)
        else:
            q = np.array(p.contorno, float)
            r = np.roll(q, -1, axis=0)
            cruz = q[:, 0] * r[:, 1] - r[:, 0] * q[:, 1]
            area, alto = cruz.sum() / 2, p.z1 - p.z0
            xy = ((q + r) * cruz[:, None]).sum(axis=0) / (6 * area)
            volume, momento = volume + abs(area) * alto, momento + abs(area) * alto * np.array([*xy, (p.z0 + p.z1) / 2])
            pontos += [np.column_stack([q, np.full(len(q), z)]) for z in (p.z0, p.z1)]
    todos = np.concatenate(pontos) * 1000
    return volume * 1e9, momento / volume * 1000, todos.min(axis=0), todos.max(axis=0)


def solidos(e) -> dict:
    """Elemento → prismas; a viga na seção dela, e não na caixa."""
    return {**solidos_do_edificio(e), **das_vigas(e)}


def comparar(e, lido) -> list[str]:
    """Uma linha por elemento; as que não batem começam com «DIFERENTE»."""
    linhas = []
    for i, prismas in solidos(e).items():
        pecas = [p for p in lido["pecas"] if p["id"].startswith(i + ":")]
        if not pecas:
            linhas.append(f"DIFERENTE {i}: não chegou ao Tekla")
            continue
        volume, centro, baixo, alto = medidas(prismas)
        no_tekla = sum(p["volume"] for p in pecas)
        cg = sum(p["volume"] * np.array(p["centro"], float) for p in pecas) / no_tekla
        desvios = (cg - centro, np.min([p["minimo"] for p in pecas], axis=0) - baixo, np.max([p["maximo"] for p in pecas], axis=0) - alto)
        ok = abs(no_tekla / volume - 1) <= FOLGA_VOLUME and all(np.abs(d).max() <= FOLGA for d in desvios)
        texto = "  ".join(f"{nome} {np.round(d, 1).tolist()}" for nome, d in zip(("centro", "mínimo", "máximo"), desvios))
        linhas.append(f"{'igual    ' if ok else 'DIFERENTE'} {i:12} {pecas[0]['perfil']:34} volume {100 * (no_tekla / volume - 1):+.2f} %  {texto} mm")
    return linhas


def perfis_de(e) -> Counter:
    """Quantos de cada perfil há em pilares, vigas e barras; os nomes dos elementos mudam na volta."""
    return Counter([*(("pilar", p.lances[0].perfil) for p in e.pilares), *(("viga", v.perfil) for pav in e.pavimentos for v in pav.vigas),
                    *(("barra", b.perfil) for b in e.barras_metalicas)])


def so_as_vigas(e, quantas: int = len(PERFIS)):
    e.pilares, e.barras_metalicas = [], []
    del e.pavimentos[1].vigas[quantas:]
    return e


def furar(envio) -> None:
    """Os furos do T na viga que vai ao Tekla: cilindros curtos, que só passam na parede deles."""
    peca = next(p for p in envio["pecas"] if p["id"].startswith(MEU + "V1"))
    peca["cortes"] = []
    for centro, direcao, d in FUROS_DO_T:
        meio = np.add(peca["inicio"], centro)
        a, b = (np.round(meio + s * 15.0 * np.array(direcao), 3).tolist() for s in (-1, 1))
        peca["cortes"].append({"classe": "Viga", "nome": "Furo", "perfil": f"D{d:g}", "material": peca["material"], "inicio": a, "fim": b})


def nc_do_estructo(nome: str, furos=()) -> nc.PecaCNC:
    """A viga reta, cortada em esquadro nas duas pontas."""
    secao = [(1000 * a, 1000 * b) for a, b in pf.contorno(pf.perfil(nome))]
    pontas = [[(x, -z, y) for z, y in secao] for x in (0.0, 1000 * VAO)]
    lados = [[pontas[0][k], pontas[0][k - 1], pontas[1][k - 1], pontas[1][k]] for k in range(len(secao))]
    return cp.do_perfil("V", nome, "ASTM A36", [pontas[0][::-1], pontas[1], *lados], furos)[0]


def comparar_nc(meu: nc.PecaCNC, dele: nc.PecaCNC) -> list[str]:
    """O que difere entre os dois arquivos; vazia quando a máquina cortaria a mesma peça."""
    def caixas(p):
        return {c.face: (min(q.x for q in c.pontos), max(q.x for q in c.pontos), min(q.y for q in c.pontos), max(q.y for q in c.pontos))
                for c in p.contornos if c.bloco == nc.EXTERNO}
    saida = [f"{nome}: {a} no Estructo e {b} no Tekla" for nome, a, b in
             (("código", meu.codigo, dele.codigo), ("comprimento", meu.comprimento, dele.comprimento), ("medidas", meu.medidas, dele.medidas))
             if (a != b if isinstance(a, str) else not np.allclose(a, b, atol=0.1))]
    def furos(p):
        em_contorno = [(c.face, (c.pontos[0].x + c.pontos[1].x) / 2, (c.pontos[0].y + c.pontos[1].y) / 2, 2 * abs(c.pontos[0].raio))
                       for c in p.contornos if c.bloco != nc.EXTERNO and len(c.pontos) == 3]
        return sorted((f, *(round(v, 1) + 0.0 for v in q)) for f, *q in [*((f.face, f.x, f.y, f.d) for f in p.furos), *em_contorno])
    if furos(meu) != furos(dele):
        saida.append(f"furos (face, x, y, diâmetro): {furos(meu)} no Estructo e {furos(dele)} no Tekla")
    minhas, dela = caixas(meu), caixas(dele)
    for f in sorted({*minhas, *dela}):
        if f not in minhas or f not in dela:
            saida.append(f"face {f}: só no {'Tekla' if f in dela else 'Estructo'}")
        elif not np.allclose(minhas[f], dela[f], atol=0.1):
            saida.append(f"face {f}: {np.round(minhas[f], 2).tolist()} no Estructo e {np.round(dela[f], 2).tolist()} no Tekla")
    return saida


def arquivos_nc(e, lido, destino: Path, furos=()) -> None:
    """Os NC das três vigas pelo próprio Tekla, com os dois modelos de exportação possíveis no nome, ao lado dos do Estructo."""
    pasta = ponte.pasta_do_tekla()
    exe = destino / "TeklaNC.exe"
    destino.mkdir(parents=True, exist_ok=True)
    csc = Path(os.environ.get("SystemRoot", r"C:\Windows")) / ponte.CSC
    r = subprocess.run([str(csc), "/nologo", "/utf8output", "/platform:x64", f"/out:{exe}", *(f"/r:{pasta / b}" for b in ponte.BIBLIOTECAS),
                        str(Path(__file__).with_name("tekla_nc.cs"))], capture_output=True, encoding="utf-8", errors="replace", timeout=60)
    if r.returncode:
        print("NC: o programa não compilou:", r.stdout)
        return
    vigas = sorted((p for p in lido["pecas"] if p["id"].startswith(MEU + "V")), key=lambda p: p["id"])
    perfis = {v.id: v.perfil for pav in e.pavimentos for v in pav.vigas}
    print(f"Numere agora o modelo {MODELO_NC} no Tekla: Numerar objetos modificados.", flush=True)
    for k, modelo in enumerate(("DSTV para perfis", "DSTV for profiles")):
        r = subprocess.run([str(exe), MODELO_NC, str(ESPERA), str(destino / str(k)), modelo, *(p["guid"] for p in vigas)], capture_output=True, encoding="utf-8", errors="replace",
                           timeout=ESPERA + 120, env={**os.environ, "ESTRUCTO_TEKLA_BIN": str(pasta)})
        print(f"NC «{modelo}»:", r.stdout, r.stderr)
        feitos = [q for q in sorted((destino / str(k)).rglob("*")) if q.is_file()]
        for q in feitos:
            texto = q.read_text(encoding="latin-1")
            print(f"--- {q.relative_to(destino)}\n{texto}")
            if q.suffix.lower().startswith(".nc"):
                meu = nc_do_estructo(perfis[vigas[int(q.relative_to(destino / str(k)).parts[0]) - 1]["id"].split(":")[0]], furos)
                print(f"--- o do Estructo\n{nc.escrever(meu)}")
                print("\n".join(comparar_nc(meu, nc.ler(texto))) or "iguais")
        if feitos or r.returncode:                                       # sem numerar não adianta tentar o outro nome
            return


def main():
    biblioteca()
    com_nc = "--nc" in sys.argv
    com_furos = com_nc and "--furos" in sys.argv
    e, lido = so_as_vigas(edificio(), 1 if com_furos else len(PERFIS)) if com_nc else edificio(), ponte.ler()
    aberto = str(lido["tekla"].get("modelo", "")).removesuffix(".db1")     # o Tekla dá o nome do arquivo
    if com_nc and (aberto != MODELO_NC or lido["pecas"]):                # numerar muda as marcas de todas as peças
        sys.exit(f"abra o modelo {MODELO_NC}, vazio; está aberto {aberto or 'nenhum'}, com {len(lido['pecas'])} peças")
    if not aberto.startswith("EST-"):
        sys.exit("abra um modelo de teste (EST-...)")
    catalogo, antes = ponte.catalogo(), {p["guid"] for p in lido["pecas"]}
    try:
        envio, simples = edificio_para_tekla(e, catalogo), edificio_para_tekla(e)
        if com_furos:
            furar(envio)
            furar(simples)
        envio.pop("malha")                                               # a do edifício que está no modelo fica
        t = time.perf_counter()
        feito = ponte.gravar(casar(envio, simples, {**lido, "pecas": [p for p in lido["pecas"] if p["id"].startswith(MEU)]}))        # o resto não se casa
        print(f"{time.perf_counter() - t:.1f} s", {k: feito[k] for k in ("criadas", "atualizadas", "avisos")})
        lido = ponte.ler()
        print("\n".join(comparar(e, lido)))
        novo, avisos = tekla_para_edificio({**lido, "pecas": [p for p in lido["pecas"] if p["id"].startswith(MEU)], "malhas": []})
        ida, volta = perfis_de(e), perfis_de(novo)
        if com_nc:
            arquivos_nc(e, lido, Path(sys.argv[sys.argv.index("--nc") + 1]), FUROS_DO_T if com_furos else ())
        print("perfis na volta:", "iguais" if ida == volta else f"DIFERENTE: faltam {dict(ida - volta)}, sobram {dict(volta - ida)}", avisos)
    finally:
        if "--deixar" not in sys.argv:
            ficam = [q["id"] for q in ponte.ler()["pecas"] if q["id"] and not q["id"].startswith(MEU)]
            r = ponte.gravar({"formato": "estructo-tekla", "versao": 1, "pecas": [], "manter": ficam, "apagar_sobras": True})
            depois = {q["guid"] for q in ponte.ler()["pecas"]}
            print("tiradas:", r["apagadas"], "o resto do modelo igual:", depois == antes)


if __name__ == "__main__":
    main()
