"""Capturas da PRE.23j: a planta do diafragma, a fôrma do pilar com as bainhas da ligação e a do pilar da ponta.

Uso: QT_QPA_PLATFORM=offscreen python tools/bench/capturar_pre23j.py <pasta de saída> (precisa do pdftoppm)
"""
from __future__ import annotations

import math
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools" / "bench")]

from capturar_pre23 import png  # noqa: E402

from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto, adicionar_edificio  # noqa: E402
from estructo.modelo import alveolares as al  # noqa: E402
from estructo.modelo import elementos as el  # noqa: E402
from estructo.modelo import pre_moldado as pm  # noqa: E402
from estructo.modelo.comandos import Historico  # noqa: E402
from estructo.modelo.vento import CasoVento  # noqa: E402

XS, YS = (0.0, 7.85, 15.70, 23.55), (0.0, 9.0)


def montar(v0: float = 45.0, parede: float = 1.60):
    """Dois pisos de 23,55 × 9 m de painéis π sobre vigas com capa; os pilares da primeira linha são paredes de `parede` m, que puxam o vento."""
    e = Edificio("Exemplo pré-moldado", pavimentos=[Pavimento("Fundação", 0.0, 4.5, "Fundação"), Pavimento("Piso 1", 4.5, 4.5, "Tipo"),
                                                    Pavimento("Cobertura", 9.0, 4.5, "Cobertura")], tipo_estrutura=pm.PRE_MOLDADA)
    p = Projeto(obra=Obra("Exemplo pré-moldado", autores=["Exemplo"]))
    adicionar_edificio(p, e)
    fund, piso, cob = e.pavimentos
    for n, (y, x) in enumerate(((y, x) for y in reversed(YS) for x in XS), 1):
        pilar = el.Pilar(f"P{n}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id, altura_fundacao=0.6)
        el.converter_pilar_antigo(e, pilar)
        el.sincronizar_lances(e, pilar)
        for lance in pilar.lances:
            lance.b, lance.h = 0.50, parede if x == XS[0] else 0.50
        e.pilares.append(pilar)
    eixos = [[(XS[0], y), (XS[-1], y)] for y in reversed(YS)] + [[(x, YS[0]), (x, YS[-1])] for x in XS]
    h = Historico(p)
    secao = next(s for s in al.secoes_pi_genericas() if abs(s.altura - 0.50) < 1e-6)
    for pav in (piso, cob):
        for k, pontos in enumerate(eixos, 1):
            pav.vigas.append(el.Viga(f"V{k}", b=0.60, h=1.00, pontos=pontos, capa_h=0.05, capa_b=0.60, capa_alma_h=0.55, capa_alma_b=0.20))
        for n, (x0, x1) in enumerate(zip(XS, XS[1:]), 1):
            laje = el.Laje(f"L{n}", contorno=[(x0, YS[0]), (x1, YS[0]), (x1, YS[1]), (x0, YS[1])], espessura=0.16)
            laje.cargas = [el.CargaAplicada("Permanente", 1.5), el.CargaAplicada("Variável", 3.0)]
            pav.lajes.append(laje)
        h.executar(al.distribuir_nas_lajes(e, [x.id for x in pav.lajes], secao, 0.05, 90.0, al.CriteriosPaineis(ate=al.ENTRADA, apoio=0.18)))
    e.vento.v0, e.vento.categoria, e.vento.classe = v0, "II", "A"
    e.vento.casos = [CasoVento(0.0, ca=1.2), CasoVento(math.pi / 2, ca=1.2)]
    p.criterios.append(Criterio("analise_acoes_horizontais", 1.0, "edifício", e.id))
    return p, e


def main(pasta: Path) -> None:
    from PySide6.QtWidgets import QApplication

    from estructo.aplicacoes import detalhar
    from estructo.desenho import saida_folha
    app = QApplication([])
    pasta.mkdir(parents=True, exist_ok=True)
    p, e = montar()
    docs, avisos = detalhar.gerar(p, e, ("diafragma", "pecas"))
    print("\n".join(avisos))
    tmp = Path(tempfile.mkdtemp())
    for doc in docs:
        nome = f"diafragma-{doc.nome.split(' - ')[0].replace(' ', '-')}" if doc.aplicacao["tipo"] == "diafragma" else ""
        if doc.aplicacao["tipo"] == "peca_pre_moldada" and doc.nome.startswith("P"):
            nome = f"forma-{doc.nome}"
        if nome:
            saida_folha.exportar_pdf_documento(doc, tmp / "d.pdf")
            png(tmp / "d.pdf", pasta / f"{nome}.png", 170)
            print(nome, doc.escala)
    del app


if __name__ == "__main__":
    main(Path(sys.argv[1]))
