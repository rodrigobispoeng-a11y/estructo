"""P.9e (critérios de emissão do memorial) e P.9f (memorial no fluxo de emissão).

Regras (PLANEJAMENTO 7.4 e o fluxo de emissão das folhas, P.7g):
- os critérios do memorial ficam na categoria Emissão, com os padrões provisórios (Resumido, por tipo, todas as
  seções, PDF — exportação só em DXF e PDF, decisão de 14/11/2026);
- o memorial é um item «Memorial de cálculo» da lista de emissão: emitido, ganha R00 e sai em PDF com o nome
  `<código>_<título>_R00.pdf`; o DXF não se aplica a ele (fica avisado);
- elemento do memorial alterado depois da emissão deixa o memorial «Atualizar», com a descrição da revisão;
- o memorial de um pavimento só junta os elementos daquele pavimento.
"""
from __future__ import annotations

from pathlib import Path

from estructo import criterios as cr
from estructo.aplicacoes import muro_desenho as md
from estructo.aplicacoes import sapata as sp
from estructo.aplicacoes import sapata_desenho as sd
from estructo.desenho import emitir as emt
from estructo.desenho import memorial_pdf as mp
from estructo.desenho import verificacao as vf
from estructo.aplicacoes import memorias as mm
from estructo.modelo import comandos as cm
from estructo.modelo import emissao as em
from tests.test_aplicacao_sapata import _dados as _sapata
from tests.test_detalhes_arvore_p7i import _com_detalhes, _pav
from tests.test_muro_p6c3 import _dados as _muro


def _com_elementos():
    projeto, e, _ = _com_detalhes()
    fundacao = _pav(e, "Fundação")
    s = sd.documento(sp.detalhar(_sapata()))
    s.pavimento_id = fundacao.id
    m = md.documento(_muro())
    e.documentos += [s, m]
    e.folhas.append(em.Folha("Memorial de cálculo", em.CONTEUDO_MEMORIAL, "A4"))
    return projeto, e, s, m


def test_criterios_do_memorial():
    assert cr.da_categoria("Emissão") == ["memorial_nivel", "memorial_agrupamento", "memorial_secoes",
                                          "memorial_formato", "memorial_texto_introducao",      # M.2
                                          "memorial_texto_execucao", "memorial_texto_controle"]
    assert [cr.POR_CHAVE[k].padrao for k in ("memorial_nivel", "memorial_agrupamento", "memorial_formato")] == [
        "Intermediário", "Por tipo de elemento", "PDF"]                # níveis de 28/11/2026
    assert cr.POR_CHAVE["memorial_formato"].opcoes == ("PDF",)
    assert em.CONTEUDO_MEMORIAL in em.CONTEUDOS_FOLHA


def test_memorias_e_grupos():
    projeto, e, s, m = _com_elementos()
    memorias, avisos = mm.memorias_do_edificio(e)
    assert [x.elemento_id for x in memorias] == [s.id, m.id] and avisos == []
    assert [g for g, _ in mp.grupos(memorias, mp.POR_TIPO, e)] == ["Fundações", "Muros"]
    assert [g for g, _ in mp.grupos(memorias, mp.POR_PAVIMENTO, e)] == ["Fundação", "Edifício"]
    so_fundacao, _ = mm.memorias_do_edificio(e, s.pavimento_id)
    assert [x.elemento_id for x in so_fundacao] == [s.id]


def test_emitir_o_memorial_em_pdf(tmp_path):
    projeto, e, s, m = _com_elementos()
    memorial = e.folhas[-1]
    # níveis (28/11/2026): o padrão é o Intermediário; aqui o Básico (o antigo Resumido) para comparar com o Completo
    copia = next(c for c in projeto.criterios if c.chave == "memorial_nivel" and c.alvo == e.id)
    copia.valor = "Básico"
    r = emt.emitir(projeto, e, [memorial.id], tmp_path / "a", "14/11/2026")
    assert [Path(p).suffix for p in r.arquivos] == [".pdf"] and r.emitidas == [memorial.id]
    pdf = Path(r.arquivos[0])
    assert pdf.name.endswith("_R00.pdf") and pdf.read_bytes().startswith(b"%PDF")
    resumido = pdf.read_bytes().count(b"/Type /Page\n")
    nova = next(f for f in r.folhas if f.id == memorial.id)
    assert (nova.status, nova.rotulo_revisao) == (em.EMITIDA, "R00")
    r = emt.emitir(projeto, e, [memorial.id], tmp_path / "b", "14/11/2026", ["dxf"])
    assert r.arquivos == [] and "só em PDF" in r.avisos[0]
    # o edifício nasce com a cópia dos padrões (escopo edifício); o engenheiro troca o nível nela
    copia.valor = "Completo"
    assert emt.opcoes_do_memorial(projeto, e)["nivel"] == "Completo"
    r = emt.emitir(projeto, e, [memorial.id], tmp_path / "c", "14/11/2026")
    assert Path(r.arquivos[0]).read_bytes().count(b"/Type /Page\n") > resumido >= 2     # capa + síntese


def test_alterar_elemento_marca_o_memorial():
    projeto, e, s, m = _com_elementos()
    memorial = e.folhas[-1]
    em.emitir(memorial, "14/11/2026")
    hist = cm.Historico(projeto)
    hist.executar(vf.alterar_detalhe(e, s.id, nome="S1 nova"))
    assert memorial.status == em.ATUALIZAR
    assert em.descricao_das_alteracoes(memorial.alteracoes) == "Alterado detalhamento da sapata S1 nova"
    pav = em.Folha("Memorial do Tipo", em.CONTEUDO_MEMORIAL, "A4", _pav(e, "Tipo").id)
    e.folhas.append(pav)
    em.emitir(pav, "14/11/2026")
    hist.executar(vf.alterar_detalhe(e, s.id, nome="S1"))
    assert pav.status == em.EMITIDA                    # a sapata é da Fundação, não do Tipo
