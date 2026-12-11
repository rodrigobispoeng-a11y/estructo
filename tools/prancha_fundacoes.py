"""P.7h (material de validação): monta e emite a prancha de sapatas e vigas alavanca do edifício de exemplo.

Uso: python tools/prancha_fundacoes.py <exemplo.estr> <pasta de saída>

Para cada sapata e viga alavanca da Fundação, cria o detalhe pela aplicação (P.6a, `aplicacoes.do_modelo`), com a
armadura de partida: o processamento ainda não entrega os esforços, então o detalhe não está dimensionado (a prancha
serve para conferir o desenho, não as armaduras). Puxa os detalhes para folhas «Armação de fundações» (P.7k; o que não cabe vai para a seguinte), salva a folha e
emite DXF e PDF (P.7l) na pasta. Grava também o projeto com a folha, para abrir no Estructo. Nada vai para o repositório.
"""
from __future__ import annotations

import copy
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def montar(projeto):
    """Detalhes das fundações no projeto e as folhas montadas; devolve (edifício, folhas, nomes, avisos)."""
    from estructo.aplicacoes import alavanca_desenho as avd
    from estructo.aplicacoes import do_modelo as dm
    from estructo.aplicacoes import sapata_desenho as sd
    from estructo_ui.janelas.alavanca import dados_iniciais as d_alav
    from estructo_ui.janelas.alavanca import sapata2_inicial
    from estructo_ui.janelas.sapata import dados_iniciais as d_sap
    e = projeto.edificios[0]
    pav = next(p for p in e.pavimentos if getattr(p, "sapatas", None))
    avisos, docs = [], []
    # a sapata de divisa e a do equilíbrio (quando é sapata) saem no detalhe da viga alavanca (P.6a4)
    em_alavanca = {i for va in getattr(pav, "vigas_alavanca", []) for i in (va.sapata_divisa, va.equilibrio)}
    for va in getattr(pav, "vigas_alavanca", []):
        d0 = d_alav()
        try:
            docs.append(avd.novo(*dm.dados_da_viga_alavanca(e, pav, va, d0, sapata2_inicial(d0))))
        except (ValueError, KeyError, IndexError, ZeroDivisionError) as erro:
            avisos.append(f"{va.nome}: {erro}")
    for s in pav.sapatas:
        if s.id in em_alavanca:
            continue
        try:
            docs.append(sd.novo(dm.dados_da_sapata(e, pav.id, s, d_sap())))
        except (ValueError, KeyError, IndexError, ZeroDivisionError) as erro:
            avisos.append(f"{s.nome}: {erro}")
    # o assunto da referência 004: «FUNDAÇÃO / DET. ARM. SAPATAS» (P.7o)
    folhas = _puxar_em_folhas(e, pav, docs, "Det. arm. sapatas", avisos, numerar_primeira=False)
    return e, folhas, [d.nome for d in docs], avisos


def _puxar_em_folhas(e, pav, docs, titulo: str, avisos: list, numerar_primeira: bool = True,
                     conteudo: str = "Armação de fundações") -> list:
    """Os documentos no projeto e puxados para folhas `conteudo` A1 (P.7k; o que não cabe vai para a
    seguinte), salvas e aguardando emissão."""
    from estructo.desenho import arvore_detalhes as ad
    from estructo.desenho import folha as fl
    from estructo.modelo import comandos as cm
    from estructo.modelo import emissao as em
    ids = []
    for doc in docs:
        novo = copy.deepcopy(doc)
        novo.pavimento_id = pav.id
        cm.aplicar(e, fl.documento_no_projeto(e, novo))
        ids.append(novo.id)
    folha = em.Folha(f"{titulo} 1" if numerar_primeira else titulo, conteudo, "A1", pav.id)
    e.folhas.append(folha)
    r = ad.puxar_com_continuacao(e, folha.id, ids, max_folhas=5)     # as de continuação: «… 2», «… 3» (P.7k)
    e.folhas += r.novas
    cm.aplicar(e, r.diferenca)
    folhas = [folha] + r.novas
    for f in folhas:
        em.salvar_folha(f)
    if r.nao_couberam:
        avisos.append("detalhe maior que a folha A1: " + ", ".join(r.nao_couberam))
    return folhas


def montar_blocos(projeto):
    """P.7n: a prancha de blocos no formato da 005 (detalhe de cada bloco, iguais num detalhe só «B1=B3» com a
    tabela «(X2)»); devolve (edifício, folhas, nomes, avisos). Armação de partida, sem esforços (Q.4d)."""
    from estructo.aplicacoes import blocos_do_modelo as bm
    from estructo.aplicacoes import estacas_do_modelo as em
    e = projeto.edificios[0]
    pav = next((p for p in e.pavimentos if getattr(p, "blocos", None)), None)
    if pav is None:
        return e, [], [], []
    docs, avisos = bm.documentos(e, pav, projeto.criterios)
    # o bloco igualado a outro (tarja «Elemento IGUALADO», 21/11/2026) vai à prancha pelo detalhe do grupo
    from estructo.desenho.tarja_igualado import tem_tarja
    docs = [d for d in docs if not tem_tarja(d)]
    # Q.9g2 (D-254): o detalhe das estacas, exatamente o do FundaCalc, na prancha dos blocos
    # (a prancha da 005 leva o detalhe em 1:50; na emissão ele vai em 1:25 na locação das estacas, 10/12/2026)
    de, ae = em.documentos(e, pav, projeto.criterios, escala=50)
    docs, avisos = docs + de, avisos + ae
    # o assunto da 005: «Det. armadura dos blocos»
    folhas = _puxar_em_folhas(e, pav, docs, "Det. armadura dos blocos", avisos, numerar_primeira=False) if docs else []
    return e, folhas, [d.nome for d in docs], avisos


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    from estructo.desenho import emitir as emt
    from estructo.modelo import arquivo
    projeto = arquivo.abrir(argv[1])
    pasta = Path(argv[2])
    e, folhas, nomes, avisos = montar(projeto)
    _e, folhas_b, nomes_b, avisos_b = montar_blocos(projeto)
    folhas, nomes, avisos = folhas + folhas_b, nomes + nomes_b, avisos + avisos_b
    r = emt.emitir(projeto, e, [f.id for f in folhas], pasta, "15/11/2026")
    e.folhas[:] = r.folhas
    arquivo.salvar(projeto, pasta / "Edificio-exemplo-fundacoes.estr")
    print("Detalhes:", ", ".join(nomes))
    for a in avisos + r.avisos:
        print("Aviso:", a)
    for p in r.arquivos:
        print("Gravado:", p)
    return 0


if __name__ == "__main__":
    from PySide6.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])
    raise SystemExit(main(sys.argv))
