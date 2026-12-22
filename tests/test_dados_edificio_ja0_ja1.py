"""JA.0 e JA.1 (15/12/2026): Dados do edifício.

JA.0: o OK da janela grava o que ela edita e mantém TODO o resto do edifício e de cada planta. Antes a lista do que
«segue do original» era escrita à mão e o OK apagava os detalhes de armadura (documentos), as vistas das folhas, os
RPUs/RTEs, a armadura das lajes importada, o redutor de sobrecarga… (achado na OBRA-7: 509 documentos → 0).

JA.1: a janela monta o edifício só para LER (pendências, «alterado», corte, ocorrências) sem cópia funda e uma vez
por atualização; o resultado tem de ser IGUAL ao do OK e o original não pode mudar.

Oráculo: o próprio original (o que a janela não edita tem de sair igual a ele, campo a campo) e a montagem completa
(cópia funda, como antes) para a montagem só para ler."""
import dataclasses
import pickle

import pytest

from estructo.desenho.documento import DocumentoDesenho
from estructo.modelo import Edificio, Obra, Pavimento, Pilar, Projeto, validar
from estructo.modelo.elementos import LancePilar
from estructo.modelo.emissao import VistaFolha
from estructo.modelo.protensao_lajes import RegiaoProtensaoUniforme

from estructo_ui.janelas import edificio as je


@dataclasses.dataclass
class _Marca:
    """Marcador nas listas livres da planta (RPU, RTE, cabos): só a identidade do conteúdo importa aqui."""
    nome: str
    id: str = ""


def _edificio() -> Edificio:
    e = Edificio("Torre", pavimentos=[
        Pavimento("Fundação", -1.0, 0.0, "Fundação"),
        Pavimento("Térreo", 0.0, 1.0, "Térreo"),
        Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=4),
        Pavimento("Cobertura", 14.52, 2.88, "Cobertura"),
    ])
    # campos que a janela não edita, com conteúdo (o padrão de cada um é vazio/None: perder = voltar ao padrão)
    e.documentos = [DocumentoDesenho(tipo="detalhe", nome="P1")]
    e.vistas_folha = [VistaFolha(documento_id=e.documentos[0].id, nome="V1")]
    e.planta_cargas = {"escala": 75}
    e.lances_no_topo = not Edificio("x").lances_no_topo
    for k, p in enumerate(e.pavimentos):
        p.redutor_sobrecarga = 0.2 + 0.1 * k
        p.rpus = [RegiaoProtensaoUniforme(f"RPU {k}", pontos=[(0.0, 0.0), (5.0, 0.0)])]
        p.rtes = [_Marca(f"RTE{k}", f"t{k}")]
        p.armadura_lajes_tqs = {"L1": {"as": 1.5 + k}}
        p.cabos_laje = [_Marca(f"C{k}", f"c{k}")]
    pil = Pilar("P1", 0.0, 0.0, lances=[LancePilar(p.id, 0.2, 0.4) for p in e.pavimentos])
    e.pilares = [pil]
    return e


@pytest.fixture
def janela(qtbot):
    e = _edificio()
    projeto = Projeto(obra=Obra("X", autores=["A"]), edificios=[e])
    j = je.JanelaEdificio(e, None, projeto)
    qtbot.addWidget(j)
    return j, e, projeto


def test_ok_mantem_tudo_o_que_a_janela_nao_edita(janela):
    j, original, _ = janela
    novo = j.edificio()
    for f in dataclasses.fields(Edificio):
        if f.name not in je.EDITADOS_EDIFICIO:
            assert getattr(novo, f.name) == getattr(original, f.name), f.name
    originais = {p.id: p for p in original.pavimentos}
    assert {p.id for p in novo.pavimentos} == set(originais)
    for pn in novo.pavimentos:
        po = originais[pn.id]
        for f in dataclasses.fields(Pavimento):
            if f.name not in je.EDITADOS_PAVIMENTO:
                assert getattr(pn, f.name) == getattr(po, f.name), (po.nome, f.name)
    # sem nada alterado, o edifício montado é igual ao original
    assert novo == original
    # e independente dele (o OK guarda cópia)
    assert novo.documentos is not original.documentos
    assert novo.pavimentos[0].rpus is not original.pavimentos[0].rpus


def test_ok_com_alteracao_nao_apaga_documentos_nem_rpus(janela, qtbot):
    j, original, _ = janela
    j.nome.setText("Torre B")
    novo = j.edificio()
    assert novo.nome == "Torre B"
    assert [d.nome for d in novo.documentos] == ["P1"]
    originais = {p.id: p for p in original.pavimentos}
    for p in novo.pavimentos:
        assert p.rpus == originais[p.id].rpus and len(p.rpus) == 1
        assert p.redutor_sobrecarga == originais[p.id].redutor_sobrecarga


def test_montagem_para_ler_igual_ao_ok_e_original_intacto(janela):
    j, original, projeto = janela
    antes = pickle.dumps(original)
    completo = j.edificio()
    leve = j._edificio_da_tela()
    assert leve == completo
    # as pendências mostradas saem iguais com a montagem só para ler
    v_c = [(p.caminho, p.mensagem) for p in validar(Projeto(edificios=[completo], regioes=[], criterios=list(projeto.criterios)))]
    v_l = [(p.caminho, p.mensagem) for p in validar(Projeto(edificios=[leve], regioes=[], criterios=list(projeto.criterios)))]
    assert v_c == v_l
    # a montagem só para ler não mexe no original (lances recalculados na cópia rasa)
    assert pickle.dumps(original) == antes
    assert leve.pilares[0] is not original.pilares[0]
    assert all(a is not b for a, b in zip(leve.pilares[0].lances, original.pilares[0].lances))


def test_atualizar_monta_o_edificio_uma_vez_sem_copia_funda(janela, monkeypatch):
    j, _, _ = janela
    contagem = {"completo": 0, "leve": 0}
    orig = je.JanelaEdificio._montar_edificio

    def contar(self, leve):
        contagem["leve" if leve else "completo"] += 1
        return orig(self, leve)
    monkeypatch.setattr(je.JanelaEdificio, "_montar_edificio", contar)
    j.nome.setText("Torre C")          # dispara a atualização da janela
    j._atualizar()
    assert contagem["completo"] == 0
    assert contagem["leve"] <= 2       # uma por atualização (o sinal do campo e a chamada acima)
