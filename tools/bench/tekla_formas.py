"""TK.3 no Tekla de verdade: envia ao modelo de teste aberto (EST-...) uma sapata chanfrada, uma viga-alavanca, um tubulão, escadas e um muro em L,
lê de volta e compara o volume e a caixa de cada peça com os do Estructo; reenvia e confere que nada dobra nem muda.

    python tools/bench/tekla_formas.py
"""
import sys
from pathlib import Path

RAIZ = Path(__file__).parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]

from estructo.modelo import Edificio, Pavimento                          # noqa: E402
from estructo.modelo import elementos as el                              # noqa: E402
from estructo.modelo.muros import Muro                                   # noqa: E402
from estructo.geometria.solidos import solidos_do_edificio               # noqa: E402
from estructo.tekla import ponte_windows as ponte                        # noqa: E402
from estructo.tekla.casar import casar                                   # noqa: E402
from estructo.tekla.enviar import edificio_para_tekla                    # noqa: E402
from estructo.tekla.marca import iguais, marca                           # noqa: E402


def edificio(x0=40.0):
    """Ao lado do edifício-exemplo, com ids fixos para o segundo envio achar as peças."""
    ret = lambda a, b: [(-a / 2, -b / 2), (a / 2, -b / 2), (a / 2, b / 2), (-a / 2, b / 2)]                    # noqa: E731
    s1 = el.Sapata("S1", id="FORMA-S1", contorno=ret(2.0, 1.6), altura=0.6, altura_borda=0.2, angulo=0.3, origem=(x0, 0.0),
                   plataforma_solta=(-0.2, 0.2, -0.3, 0.3))
    s2 = el.Sapata("S2", id="FORMA-S2", contorno=ret(1.2, 1.2), altura=0.6, altura_borda=0.6, origem=(x0 + 5.0, 0.0))
    pav = Pavimento("Fundação", id="FORMA-PAV", cota=0.0, pe_direito=3.0)
    pav.sapatas = [s1, s2]
    pav.vigas_alavanca = [el.VigaAlavanca("VA1", id="FORMA-VA1", sapata_divisa="FORMA-S1", equilibrio="FORMA-S2", b=0.25, h=0.60)]
    pav.tubuloes = [el.Tubulao("T1", id="FORMA-T1", origem=(x0 + 10.0, 0.0))]
    pav.muros = [Muro("M1", id="FORMA-M1", pontos=[(x0, 5.0), (x0 + 5.0, 5.0), (x0 + 5.0, 9.0)], espessura_base=0.30, dente=True)]
    pav.escadas = [el.Escada("E1", id="FORMA-E1", pontos=[(x0 + 8.0, 4.0), (x0 + 12.2, 4.0)], desnivel_inicio=2.8),
                   el.Escada("E2", id="FORMA-E2", tipo="Espinha de peixe", degraus_com_espelho=True, pontos=[(x0 + 8.0, 7.0), (x0 + 12.2, 7.0)], desnivel_inicio=2.8),
                   el.Escada("E3", id="FORMA-E3", tipo="Em U", pontos=[(x0 + 8.0, 10.0), (x0 + 11.0, 10.0)], desnivel_inicio=2.8)]
    return Edificio(nome="OBRA-1", pavimentos=[pav])


def main():
    e = edificio()
    lido = ponte.ler()
    if not str(lido["tekla"].get("modelo", "")).startswith("EST-"):
        sys.exit("abra um modelo de teste (EST-...)")
    envio, simples = edificio_para_tekla(e, ponte.catalogo()), edificio_para_tekla(e)
    envio.pop("malha")                                                   # a do edifício que está no modelo fica
    for vez in (1, 2):
        feito = ponte.gravar(casar(envio, simples, lido))
        print({k: feito[k] for k in ("criadas", "atualizadas", "avisos")})
        lido = ponte.ler()
        volume = {i: sum(p.volume for p in ps) for i, ps in solidos_do_edificio(e).items()}
        for i, v in volume.items():
            pecas = [p for p in lido["pecas"] if p["id"].startswith(i + ":")]
            mudou = sum(not iguais(marca(p), p["base"]) for p in pecas)
            print(f"{i:10} {len(pecas):3} peça(s)  Estructo {v:.4f} m³  Tekla {sum(p['volume'] for p in pecas) / 1e9:.4f} m³  marca diferente: {mudou}")
        if vez == 1:
            print("z:", [(p["nome"], p["minimo"][2], p["maximo"][2]) for p in lido["pecas"] if p["id"].startswith(("FORMA-S1", "FORMA-T1", "FORMA-M1"))])


if __name__ == "__main__":
    main()
