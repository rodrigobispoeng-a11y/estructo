"""BP.2d no Tekla de verdade: envia ao modelo de teste aberto (EST-...) o T, o I de mesas diferentes e a cantoneira de abas desiguais do escritório, cada um
como viga, pilar e barra inclinada; lê de volta e compara com os sólidos do Estructo o volume, a caixa e o centro de gravidade, que diz para que lado
ficaram a mesa e a quina. Com `--nc`, o Tekla grava em PASTA os arquivos NC das três vigas (`tekla_nc.cs`), e eles saem na tela para comparar com os
de `aco/cnc_dstv`. No fim, tira do modelo só o que pôs.

    python tools/bench/tekla_perfis_do_escritorio.py [--nc PASTA] [--deixar]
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
from estructo.geometria.solidos import solidos_do_edificio               # noqa: E402
from estructo.geometria.solidos_metalicos import das_vigas               # noqa: E402
from estructo.modelo import Edificio, Pavimento                          # noqa: E402
from estructo.modelo import elementos as el                              # noqa: E402
from estructo.modelo.barras_metalicas import BarraMetalica               # noqa: E402
from estructo.tekla import ponte_windows as ponte                        # noqa: E402
from estructo.tekla.casar import casar                                   # noqa: E402
from estructo.tekla.enviar import edificio_para_tekla                    # noqa: E402
from estructo.tekla.receber import tekla_para_edificio                   # noqa: E402

MEU = "PERF-"
FOLGA, FOLGA_VOLUME = 2.0, 0.02                                          # mm; e a parte do volume, pelos raios que o Tekla não desenha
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
        topo.vigas.append(el.Viga(f"V{k}", id=f"{MEU}V{k}", perfil=p.nome, pontos=[(x0 + 3.0, y), (x0 + 6.0, y)]))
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


def arquivos_nc(lido, destino: Path) -> None:
    """Os NC das três vigas pelo próprio Tekla, com os dois modelos de exportação possíveis no nome."""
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
    for k, modelo in enumerate(("DSTV para perfis", "DSTV for profiles")):
        r = subprocess.run([str(exe), str(destino / str(k)), modelo, *(p["guid"] for p in vigas)], capture_output=True, encoding="utf-8", errors="replace",
                           timeout=120, env={**os.environ, "ESTRUCTO_TEKLA_BIN": str(pasta)})
        print(f"NC «{modelo}»:", r.stdout, r.stderr)
        feitos = [q for q in sorted((destino / str(k)).rglob("*")) if q.is_file()]
        for q in feitos:
            print(f"--- {q.relative_to(destino)}\n{q.read_text(encoding='latin-1')}")
        if feitos:
            return


def main():
    biblioteca()
    e, lido = edificio(), ponte.ler()
    if not str(lido["tekla"].get("modelo", "")).startswith("EST-"):
        sys.exit("abra um modelo de teste (EST-...)")
    catalogo, antes = ponte.catalogo(), {p["guid"] for p in lido["pecas"]}
    try:
        envio, simples = edificio_para_tekla(e, catalogo), edificio_para_tekla(e)
        envio.pop("malha")                                               # a do edifício que está no modelo fica
        t = time.perf_counter()
        feito = ponte.gravar(casar(envio, simples, {**lido, "pecas": [p for p in lido["pecas"] if p["id"].startswith(MEU)]}))        # o resto não se casa
        print(f"{time.perf_counter() - t:.1f} s", {k: feito[k] for k in ("criadas", "atualizadas", "avisos")})
        lido = ponte.ler()
        print("\n".join(comparar(e, lido)))
        novo, avisos = tekla_para_edificio({**lido, "pecas": [p for p in lido["pecas"] if p["id"].startswith(MEU)], "malhas": []})
        ida, volta = perfis_de(e), perfis_de(novo)
        if "--nc" in sys.argv:
            arquivos_nc(lido, Path(sys.argv[sys.argv.index("--nc") + 1]))
        print("perfis na volta:", "iguais" if ida == volta else f"DIFERENTE: faltam {dict(ida - volta)}, sobram {dict(volta - ida)}", avisos)
    finally:
        if "--deixar" not in sys.argv:
            ficam = [q["id"] for q in ponte.ler()["pecas"] if q["id"] and not q["id"].startswith(MEU)]
            r = ponte.gravar({"formato": "estructo-tekla", "versao": 1, "pecas": [], "manter": ficam, "apagar_sobras": True})
            depois = {q["guid"] for q in ponte.ler()["pecas"]}
            print("tiradas:", r["apagadas"], "o resto do modelo igual:", depois == antes)


if __name__ == "__main__":
    main()
