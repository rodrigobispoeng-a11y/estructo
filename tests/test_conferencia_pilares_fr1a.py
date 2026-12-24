"""FR.1a (05/12/2026): conferência automática dos pilares pelo checklist de desenho de referência (procedimento França
9301, D-1060). Só leitura do modelo e dos detalhes; o oráculo de cada caso é a fôrma do edifício-exemplo e a conta à mão
escrita no teste.

Edifício-exemplo (`exemplos/Edificio-exemplo-completo.estr`): 12 pilares, 7 detalhes (P1=P4=P9, P3=P5, P6=P7 e P10=P11
igualados), CAA II, cobrimento de pilar 30 mm (tabela 7.2, CAA II, viga/pilar: 30 mm). P6, P7, P10 e P11 sobem até o
pavimento Reservatório (lance de 25 × 50 cm).
"""
from __future__ import annotations

import copy

import pytest

from estructo import avisos as av
from estructo import conferencia as cf
from estructo.conferencia import pilares as cp
from estructo.modelo import arquivo


@pytest.fixture(scope="module")
def _original():
    return arquivo.abrir("exemplos/Edificio-exemplo-completo" + arquivo.EXTENSAO)


@pytest.fixture
def projeto(_original):
    return copy.deepcopy(_original)


def _itens(projeto):
    return {it.codigo: it for it in cp.conferir(projeto, projeto.edificios[0])}


def _doc(e, nome):
    return next(d for d in e.documentos if d.nome == nome)


def _pilar(e, nome):
    return next(p for p in e.pilares if p.nome == nome)


@pytest.mark.norma("NBR 6118", "7.4.7.6")
def test_exemplo_so_o_cobrimento_do_reservatorio_alerta(projeto):
    """Tabela 7.2, nota c: superfícies em contato com a água do reservatório com o cobrimento da CAA IV; linha
    viga/pilar, CAA IV = 50 mm (Δc = 10 mm). O detalhe dos 4 pilares do reservatório tem 30 mm (o da CAA II): alerta.
    Os outros itens verificáveis estão OK no exemplo; os da FR.2 ficam NÃO VERIFICÁVEL."""
    itens = _itens(projeto)
    assert list(itens) == [f"FR-PIL-{k:02d}" for k in range(1, 11)]
    for c in ("FR-PIL-01", "FR-PIL-02", "FR-PIL-03", "FR-PIL-04", "FR-PIL-05"):
        assert itens[c].situacao == cf.OK, (c, itens[c].ocorrencias)
    i6 = itens["FR-PIL-06"]
    assert i6.situacao == cf.ALERTA
    assert sorted(o.elemento for o in i6.ocorrencias) == ["P10", "P11", "P6", "P7"]
    assert all("30 mm" in o.mensagem and "50 mm" in o.mensagem for o in i6.ocorrencias)
    assert itens["FR-PIL-05"].observacao == "12 pilares sobre bloco ou sapata com arranque e gancho"
    # FR.2a: o acréscimo da sapata fica desligado (D-1063) e o detalhe gravado do exemplo, de antes da regra do
    # reservatório, termina as barras no fundo da caixa: os 4 pilares do núcleo alertam no FR-PIL-08
    assert itens["FR-PIL-07"].situacao == cf.NAO_VERIFICAVEL and "9 pilares" in itens["FR-PIL-07"].observacao
    i8 = itens["FR-PIL-08"]
    assert i8.situacao == cf.ALERTA
    assert sorted(o.elemento for o in i8.ocorrencias) == ["P10", "P11", "P6", "P7"]
    assert all("terminam no fundo" in o.mensagem and "100 cm" in o.mensagem for o in i8.ocorrencias)
    # FR.2c1 (D-1161): nenhum pilar do exemplo em balanço (β = 1), tracionado ou de compatibilização
    assert itens["FR-PIL-09"].situacao == cf.OK and "nenhum pilar" in itens["FR-PIL-09"].observacao
    assert itens["FR-PIL-10"].situacao == cf.NAO_VERIFICAVEL and itens["FR-PIL-10"].observacao


def test_cobrimento_do_usuario_para_a_agua_vale(projeto):
    """Com o cobrimento «em contato com a água» informado pelo usuário em 30 mm, o detalhe de 30 mm atende."""
    projeto.edificios[0].cobrimentos_usuario["em contato com a água"] = 30.0
    assert _itens(projeto)["FR-PIL-06"].situacao == cf.OK


def test_pilar_sem_detalhe_e_pilar_que_nao_se_detalha(projeto):
    """Sem o detalhe do P2, ele aparece; o P8 sem detalhe e marcado «não detalhar» aparece com outra mensagem."""
    e = projeto.edificios[0]
    e.documentos.remove(_doc(e, "P2 Lances 1 - 6"))
    e.documentos.remove(_doc(e, "P8 Lances 1 - 6"))
    _pilar(e, "P8").detalhar = False
    oc = {o.elemento: o.mensagem for o in _itens(projeto)["FR-PIL-01"].ocorrencias}
    assert set(oc) == {"P2", "P8"}
    assert oc["P2"] == "pilar sem detalhe de armadura" and "não detalhar" in oc["P8"]


def test_sem_nenhum_detalhe_os_itens_do_detalhe_nao_sao_verificaveis(projeto):
    e = projeto.edificios[0]
    e.documentos = [d for d in e.documentos if (d.aplicacao or {}).get("tipo") != "pilar"]
    itens = _itens(projeto)
    for c in ("FR-PIL-01", "FR-PIL-02", "FR-PIL-03", "FR-PIL-04", "FR-PIL-05"):
        assert itens[c].situacao == cf.NAO_VERIFICAVEL
    # o cobrimento cai no do pilar (30 mm pela CAA II) e continua conferido
    assert itens["FR-PIL-06"].situacao == cf.ALERTA


def test_secao_da_forma_alterada_depois_do_detalhe(projeto):
    """P2 passa de 20 × 50 para 25 × 50 cm no Tipo: as 6 ocorrências do Tipo divergem do detalhe. Com a mudança só
    como exceção da ocorrência 3 do Tipo, só o «Tipo 3» diverge."""
    e = projeto.edificios[0]
    p2 = _pilar(e, "P2")
    tipo = next(pv for pv in e.pavimentos if pv.nome == "Tipo")
    p2.lance(tipo.id).b = 0.25
    msgs = [o.mensagem for o in _itens(projeto)["FR-PIL-02"].ocorrencias]
    assert len(msgs) == 6 and all("detalhe 20 × 50 cm, fôrma 25 × 50 cm" in m for m in msgs)
    p2.lance(tipo.id).b = 0.20
    p2.excecoes = {f"{tipo.id}#3": {"b": 0.25}}
    msgs = [o.mensagem for o in _itens(projeto)["FR-PIL-02"].ocorrencias]
    assert msgs == ["lance Tipo 3: detalhe 20 × 50 cm, fôrma 25 × 50 cm"]


def test_lance_a_mais_na_forma(projeto):
    """P2 passa a morrer no Reservatório, com o lance dele na fôrma; o detalhe para na Cobertura."""
    from estructo.modelo.elementos import LancePilar
    e = projeto.edificios[0]
    res = next(pv for pv in e.pavimentos if pv.nome == "Reservatório")
    p2 = _pilar(e, "P2")
    p2.lances.append(LancePilar(res.id, 0.2, 0.5))
    p2.morre_pavimento_id = res.id
    oc = _itens(projeto)["FR-PIL-02"].ocorrencias
    assert [o.elemento for o in oc] == ["P2"] and "Reservatório" in oc[0].mensagem


def test_armadura_que_cresce_para_cima(projeto):
    """D-228: o Tipo 2 do P2 com 8 barras sobre 6 do Tipo 1, e a Cobertura com ø 12,5 sobre ø 10."""
    e = projeto.edificios[0]
    lances = _doc(e, "P2 Lances 1 - 6").aplicacao["dados"]["lances"]
    lances[2]["n_barras"] = 8
    lances[7]["bitola_mm"] = 12.5
    msgs = [o.mensagem for o in _itens(projeto)["FR-PIL-03"].ocorrencias]
    assert msgs == ["lance Tipo 2 com 8 ø 10 sobre Tipo 1 com 6 ø 10",
                    "lance Cobertura com 6 ø 12,5 sobre Tipo 6 com 6 ø 10"]


def test_pilar_quadrado_com_arranjo_assimetrico(projeto):
    """Lance de 40 × 40 com 2 barras por face em x e 3 em y (arranjo [2, 3]): alerta; [3, 3] atende."""
    e = projeto.edificios[0]
    la = _doc(e, "P2 Lances 1 - 6").aplicacao["dados"]["lances"][0]
    la["b"], la["h"], la["arranjo"] = 0.4, 0.4, [2, 3]
    oc = _itens(projeto)["FR-PIL-04"].ocorrencias
    assert [o.mensagem for o in oc] == ["lance Térreo de 40 × 40 cm com 2 barras numa face e 3 na outra"]
    la["arranjo"] = [3, 3]
    assert _itens(projeto)["FR-PIL-04"].situacao == cf.OK


def test_arranque_e_gancho_na_fundacao(projeto):
    e = projeto.edificios[0]
    d2 = _doc(e, "P2 Lances 1 - 6").aplicacao["dados"]
    d8 = _doc(e, "P8 Lances 1 - 6").aplicacao["dados"]
    d2["embutimento_arranque"] = None
    d8["armacao"]["gancho_arranque_cm"] = 0
    oc = {o.elemento: o.mensagem for o in _itens(projeto)["FR-PIL-05"].ocorrencias}
    assert oc == {"P2": "pilar sobre bloco ou sapata sem arranque no detalhe", "P8": "arranque sem gancho no pé"}
    # tirante não tem arranque comprimido: fica de fora
    d2["armacao"]["tirante"] = True
    assert {o.elemento for o in _itens(projeto)["FR-PIL-05"].ocorrencias} == {"P8"}


def test_pilar_sem_bloco_nem_sapata_lancados_nao_alerta_o_gancho(projeto):
    """D-581: sem fundação lançada (transição, apoio em pilar ou cortina) o arranque é reto, sem gancho, de propósito.
    Tirando o P8 da lista da fundação dele, o gancho 0 não alerta e a contagem cai de 12 para 11."""
    from estructo.aplicacoes.pilares_do_modelo import fundacao_do_pilar
    e = projeto.edificios[0]
    p8 = _pilar(e, "P8")
    fundacao_do_pilar(e, p8).pilares.remove(p8.id)
    _doc(e, "P8 Lances 1 - 6").aplicacao["dados"]["armacao"]["gancho_arranque_cm"] = 0
    it = _itens(projeto)["FR-PIL-05"]
    assert it.situacao == cf.OK and it.observacao.startswith("11 pilares")


def test_detalhes_igualados_valem_para_cada_pilar(projeto):
    det = cp.detalhes_de_pilares(projeto.edificios[0])
    assert {"P1", "P4", "P9", "P6", "P7"} <= set(det) and det["P4"] is det["P9"]


def test_central_recebe_um_aviso_por_ocorrencia_sem_bloquear(projeto):
    e = projeto.edificios[0]
    central = av.montar_central(projeto, e)
    lista = [a for a in central.avisos(origem=av.CONFERENCIA) if a.codigo.startswith("FR-PIL")]   # FR.1c soma outros
    assert sorted(a.codigo for a in lista) == ["FR-PIL-06"] * 4 + ["FR-PIL-08"] * 4     # FR-PIL-08: FR.2a
    lista = [a for a in lista if a.codigo == "FR-PIL-06"]
    assert all(a.gravidade == av.AVISO and a.elemento_id and a.ponto is not None for a in lista)
    p6 = _pilar(e, "P6")
    a6 = next(a for a in lista if a.elemento_id == p6.id)
    assert a6.ponto == (p6.x, p6.y) and a6.mensagem.startswith("P6: cobrimento 30 mm")


def test_secao_do_memorial(projeto):
    from estructo import memoria as me
    (sec,) = cf.secoes_do_memorial(projeto, projeto.edificios[0])
    assert sec.titulo == "Conferência do projeto"
    tab, det = [b for b in sec.blocos if isinstance(b, me.Tabela)]
    pil = [ln for ln in tab.linhas if ln[0].startswith("FR-PIL")]          # as lajes (FR.1b) vêm depois
    assert [ln[0] for ln in pil] == [f"FR-PIL-{k:02d}" for k in range(1, 11)]
    assert [ln[2] for ln in pil].count(cf.NAO_VERIFICAVEL) == 2          # FR-PIL-07 e 10 (FR.2a liga o 08, FR.2c1 o 09)
    assert all("D-10" not in ln[3] and "FR.2" not in ln[3] for ln in tab.linhas)   # nada interno no memorial
    assert [ln[1] for ln in det.linhas if ln[0].startswith("FR-PIL")] == ["P6, P7, P10, P11"] * 2   # 06 e 08, juntos (RE.1)


def test_memorial_pdf_traz_a_conferencia(projeto, tmp_path):
    from estructo.desenho import memorial_pdf as mp
    from estructo.modelo import emissao as em
    from tests.test_saida_folha_p7f import _conteudo_pdf
    e = projeto.edificios[0]
    caminho = tmp_path / "m.pdf"
    mp.gerar_pdf(projeto, e, em.Folha("M", em.CONTEUDO_MEMORIAL, "A4"), [], caminho, mp.COMPLETO)
    texto = _conteudo_pdf(caminho).decode("cp1252", errors="replace")
    assert "FR-PIL-06" in texto and "FR-PIL-10" in texto


def test_item_invalido():
    with pytest.raises(ValueError):
        cf.ItemConferencia("X", "x", "TALVEZ")
    with pytest.raises(ValueError):
        cf.ItemConferencia("X", "x", cf.ALERTA)


def test_fr_pil_09_alerta_pilar_em_balanco_com_emenda_de_compressao(projeto):
    # FR.2c1 (D-1161): o P1 do exemplo marcado em balanço numa direção (β = 2), com o detalhe salvo antes (emendas de
    # 40φ do escritório, φ12,5: 50 cm): alerta, porque 2·ℓb em C30 = 2·416,97 mm → 85 cm (à mão, como no
    # test_franca_fr2c1_pilares); os outros não pedem 2·ℓb. Com as emendas de 85 cm (ou mais): OK.
    e = projeto.edificios[0]
    p1 = _pilar(e, "P1")
    p1.flambagem_y = 2.0
    i9 = _itens(projeto)["FR-PIL-09"]
    assert i9.situacao == cf.ALERTA and [o.elemento for o in i9.ocorrencias] == ["P1"]
    assert "2·ℓb" in i9.ocorrencias[0].mensagem and "50 cm < 85 cm" in i9.ocorrencias[0].mensagem
    for d in e.documentos:
        arm = ((d.aplicacao or {}).get("dados") or {}).get("armacao") or {}
        for em in arm.get("emendas") or ():
            em["comprimento_cm"] = 120          # acima de 2·ℓb de qualquer bitola do exemplo
    assert _itens(projeto)["FR-PIL-09"].situacao == cf.OK
