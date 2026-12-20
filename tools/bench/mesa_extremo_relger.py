"""Mesa do negativo nos apoios extremos (D-2305/D-2323) do Estructo × BCs das pontas extremas do RELGER do TQS.

Uso: python tools/bench/mesa_extremo_relger.py <pickle do diag_vigas_obra.py> <pasta da obra TQS>

Para cada viga do pickle com apoio extremo nas pontas (1º apoio do vão 1 e último do último vão), a largura bw + abas
com a zona de negativos lida entre os eixos dos apoios (D-2305) e entre os eixos efetivos (D-2323), contra o «BCs» da
ponta (coluna esquerda do vão 1, direita do último vão), e com o «a» a partir do eixo efetivo do apoio extremo
(VI.11z36). Imprime as diferenças e o total de iguais (±0,5 cm).
"""
import pickle
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def _bcs_pontas(bloco: str) -> tuple[float | None, float | None]:
    linhas = [ln for ln in bloco.splitlines() if "M[-]Min" in ln]
    if not linhas:
        return None, None
    esq = re.findall(r"BCs=\s*([\d.]+)", linhas[0])
    dir_ = re.findall(r"BCs=\s*([\d.]+)", linhas[-1])
    return (float(esq[0]) / 100 if esq else None), (float(dir_[-1]) / 100 if len(dir_) else None)


def main() -> None:
    from estructo.tqs import normalizar_nome
    from estructo.vigas import dimensionamento as dm
    dados = pickle.load(open(sys.argv[1], "rb"))
    tot = {"eixos": 0, "efetivos": 0, "a efetivo": 0}
    n = 0
    for rel in sorted(Path(sys.argv[2]).glob("*/VIGAS/RELGER.LST")):
        planta = rel.parent.parent.name
        vs = {normalizar_nome(k): v for k, v in dados.get(planta.strip().upper(), {}).items()}
        for bloco in rel.read_text(encoding="latin1").split("Viga=")[1:]:
            nome = bloco.split()[1]
            vp = vs.get(normalizar_nome(nome))
            if vp is None or vp.entrada is None or vp.dimensionamento is None or not vp.entrada.mesas:
                continue
            ent, env = vp.entrada, vp.dimensionamento.envoltoria
            apoios = sorted(ent.apoios, key=lambda a: a.s0)
            for ap, bcs in zip((apoios[0], apoios[-1]), _bcs_pontas(bloco)):
                v = ent.vao_extremo(ap)
                if v is None or bcs is None or ent.mesa_vao(v) is None:
                    continue
                bw, h = ent.secao_vao(v)
                bfs = {}
                for modo, he, ha in (("eixos", None, None), ("efetivos", h, None), ("a efetivo", h, h)):
                    a = dm.zona_negativa_extremo(ent, env, ap, h_efetivo=he, h_a_efetivo=ha)
                    m = (ent.mesa_apoio_extremo(ap, a) if a is not None else None) or ent.mesa_vao(v)
                    bfs[modo] = bw + m[0]
                    tot[modo] += abs(bfs[modo] - bcs) <= 0.0055
                n += 1
                if any(abs(b - bcs) > 0.0055 for b in bfs.values()):
                    print(f"  {planta:10s} {nome:5s} {ap.nome:5s} TQS {bcs:.2f}  eixos {bfs['eixos']:.3f}  "
                          f"efetivos {bfs['efetivos']:.3f}  a efetivo {bfs['a efetivo']:.3f}")
    print(f"pontas extremas: {n}; iguais entre eixos {tot['eixos']}, entre eixos efetivos {tot['efetivos']}, "
          f"com o «a» do eixo efetivo do apoio extremo (D-2323) {tot['a efetivo']}")


if __name__ == "__main__":
    main()
