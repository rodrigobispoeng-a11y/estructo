"""FR.5a (06/12/2026): conferência das regras de detalhamento de lajes do procedimento França 9503 e da casa de máquinas
do checklist 9501 (D-1168). Só leitura das plantas de armadura; o oráculo é a regra aplicada à mão em cada caso.

Edifício-exemplo com as plantas de lajes geradas por `laje_desenho.documentos`. Na Cobertura todos os positivos são
ø5 c/15 (espaçamento abaixo dos 16 cm do 9503) e os negativos são de 200, 300 e 400 cm sobre vigas de 15 cm (no
Térreo as vigas têm 20 cm).

Oráculos à mão:
- ø12,5 c/10: As = π·1,25²/4 / 0,10 = 1,22718 / 0,10 = 12,272 cm²/m (o limite da casa de máquinas, 12,27);
- ø5 c/15 com 2 barras por posição: As = 2·π·0,5²/4 / 0,15 = 2·0,19635 / 0,15 = 2,618 cm²/m;
- faixa de 7 barras c/15: 7·0,15 = 1,05 m < 2,00 m; de 14 barras c/15: 2,10 m;
- série da NBR 7480: 6,3 → 8 é uma bitola acima; 6,3 → 10 são duas.
"""
from __future__ import annotations

import copy
import math

import pytest

from estructo import conferencia as cf
from estructo.conferencia import lajes as cl
from estructo.conferencia import lajes_9503 as fr
from estructo.lajes import dimensionamento as dm
from estructo.modelo import Criterio, arquivo

# D-2239: oráculos com a ponta plastificada de 0,01 cm (leitura da D-377)
pytestmark = pytest.mark.usefixtures("lajes_materiais_classe_antes_d2430", "fundacoes_materiais_classe_antes_d2430", "plastificado_antes_d2239")


@pytest.fixture(scope="module")
def _com_plantas(padroes_antes_da_d2240_modulo, celulas_antes_d2414_modulo):   # D-2240: com a faixa da malha do TQS,
    # a L6 do Tipo (furo) fica sem detalhe (Md junto do furo 43 kN·m/m em h = 12 cm); os oráculos são da faixa antiga.
    # D-2414: e de antes das células sem fôrma da nervurada (com elas a contagem de lajes com furo muda)
    from estructo.aplicacoes import laje_desenho as ld
    p = arquivo.abrir("exemplos/Edificio-exemplo-completo" + arquivo.EXTENSAO)
    docs, _ = ld.documentos(p, p.edificios[0])
    p.edificios[0].documentos += docs
    return p


@pytest.fixture
def projeto(_com_plantas):
    return copy.deepcopy(_com_plantas)


def _itens(projeto):
    return {it.codigo: it for it in cl.conferir(projeto, projeto.edificios[0])}


def _pav(e, nome):
    return next(p for p in e.pavimentos if p.nome == nome)


def _planta(e, nome, face):
    return cl.plantas_de_lajes(e)[_pav(e, nome).id][face]


def _com_papel(doc, papeis):
    """Objetos com ferro e papel entre `papeis`."""
    return [o for o in doc.objetos if getattr(o, "ferro", None) is not None
            and (doc.aplicacao["papeis"].get(o.id) or [None, None])[1] in papeis]


POSITIVOS = (dm.PRINCIPAL, dm.SECUNDARIA, dm.POSITIVA_2D)


# --- funções puras --------------------------------------------------------------------------------------------------

def test_area_por_metro_a_mao():
    from estructo.desenho.ferro_desenho import Ferro
    f = Ferro(bitola=12.5, faixa=[(0, 0), (0, 4), 0.10, 41])
    assert fr.area_por_metro(f) == pytest.approx(math.pi * 1.25 ** 2 / 4 / 0.10)
    assert fr.area_por_metro(f) == pytest.approx(12.272, abs=1e-3)
    g = Ferro(bitola=5.0, faixa=[(0, 0), (0, 4), 0.15, 27], grupos=2)
    assert fr.area_por_metro(g) == pytest.approx(2.618, abs=1e-3)
    assert fr.area_por_metro(Ferro(bitola=5.0)) is None


def test_largura_da_faixa_n_vezes_s():
    from estructo.desenho.ferro_desenho import Ferro
    assert fr.largura_da_faixa(Ferro(faixa=[(0, 0), (0, 0.9), 0.15, 7])) == pytest.approx(1.05)
    assert fr.largura_da_faixa(Ferro(faixa=[(0, 0), (0, 0.9), 0.15])) == pytest.approx(1.05)   # sem n: linha + s
    assert fr.largura_da_faixa(Ferro()) is None


def test_bitola_acima_pela_serie_da_nbr_7480():
    assert fr.bitola_acima(8.0, 6.3) == 1
    assert fr.bitola_acima(10.0, 6.3) == 2
    assert fr.bitola_acima(6.3, 6.3) == 0
    assert fr.bitola_acima(5.0, 6.3) == -1


# --- edifício-exemplo -----------------------------------------------------------------------------------------------

def test_exemplo(projeto):
    it = _itens(projeto)
    oc12 = it["FR-LAJ-12"].ocorrencias
    assert it["FR-LAJ-12"].situacao == cf.ALERTA
    assert all(o.mensagem.endswith("fora de 16 a 20 cm") for o in oc12)
    assert {o.elemento.split(" (")[1].split(" - ")[0] for o in oc12} >= {"Térreo", "Cobertura"}
    assert not any("Cobertura" in o.elemento and "c/20" in o.mensagem for o in oc12)
    for c in ("FR-LAJ-13", "FR-LAJ-15", "FR-LAJ-16", "FR-LAJ-17"):
        assert it[c].situacao == cf.OK, (c, it[c].ocorrencias)
    assert it["FR-LAJ-16"].observacao == "nenhum negativo sobre pilar"
    assert it["FR-LAJ-17"].observacao == "nenhuma laje maciça de garagem detalhada"
    assert it["FR-LAJ-09"].situacao == cf.NAO_VERIFICAVEL
    assert "poço do elevador" in it["FR-LAJ-09"].observacao
    # FR-LAJ-14: só as faixas do agrupamento do positivo (Tipo L1/L4 e Reservatório); as junto de furo ficam à mão
    oc14 = it["FR-LAJ-14"].ocorrencias
    assert oc14 and not any("Térreo" in o.elemento for o in oc14)
    assert it["FR-LAJ-14"].observacao.endswith("faixas junto de furo ou abertura conferidas à mão")


def test_planta_antiga_sem_papeis_nao_verificavel(projeto):
    e = projeto.edificios[0]
    for doc in e.documentos:
        (doc.aplicacao or {}).pop("papeis", None)
    it = _itens(projeto)
    for k in (9, 12, 13, 14, 15, 16, 17):
        assert it[f"FR-LAJ-{k:02d}"].situacao == cf.NAO_VERIFICAVEL
        assert it[f"FR-LAJ-{k:02d}"].observacao == fr.SEM_PAPEIS


def test_sem_plantas_nao_verificavel():
    p = arquivo.abrir("exemplos/Edificio-exemplo-completo" + arquivo.EXTENSAO)
    it = _itens(p)
    assert all(it[f"FR-LAJ-{k}"].situacao == cf.NAO_VERIFICAVEL for k in range(12, 18))


# --- FR-LAJ-12 espaçamento do positivo -----------------------------------------------------------------------------

@pytest.mark.parametrize("s, alerta", [(0.15, True), (0.16, False), (0.20, False), (0.21, True)])
def test_espacamento_do_positivo_16_a_20(projeto, s, alerta):
    e = projeto.edificios[0]
    for doc in cl.plantas_de_lajes(e)[_pav(e, "Cobertura").id].values():
        for o in _com_papel(doc, POSITIVOS):
            o.ferro.faixa = [o.ferro.faixa[0], o.ferro.faixa[1], s, *o.ferro.faixa[3:]]
    oc = [o for o in _itens(projeto)["FR-LAJ-12"].ocorrencias if "Cobertura" in o.elemento]
    assert bool(oc) is alerta


def test_limites_do_espacamento_sao_criterios(projeto):
    e = projeto.edificios[0]
    projeto.criterios.append(Criterio("lajes_conferencia_positivo_s_min", 0.15, "edifício", e.id))
    oc = [o for o in _itens(projeto)["FR-LAJ-12"].ocorrencias if "Cobertura" in o.elemento]
    assert not oc                                     # ø5 c/15 passa com o mínimo em 15 cm


# --- FR-LAJ-13 ferro complementar ------------------------------------------------------------------------------------

def _complementar(projeto, bitola, comprimento_cm, quantidade=7):
    """Na L1 da Cobertura, uma faixa de `quantidade` barras c/15 em x ao lado da básica (ø5 c/15 de 33 barras), com
    outra bitola e comprimento."""
    e = projeto.edificios[0]
    doc = _planta(e, "Cobertura", cl.INFERIOR)
    l1 = next(la for la in _pav(e, "Cobertura").lajes if la.nome == "L1")
    base = next(o for o in _com_papel(doc, POSITIVOS) if doc.aplicacao["papeis"][o.id][0] == l1.id
                and cl._direcao(o.ferro) == "x")
    novo = copy.deepcopy(base)
    novo.id = "complementar"
    novo.ferro.bitola, novo.ferro.comprimento_cm, novo.ferro.marca = bitola, comprimento_cm, 99
    novo.ferro.faixa = [novo.ferro.faixa[0], novo.ferro.faixa[1], 0.15, quantidade]
    doc.objetos.append(novo)
    doc.aplicacao["papeis"][novo.id] = list(doc.aplicacao["papeis"][base.id])
    return [o for o in _itens(projeto)["FR-LAJ-13"].ocorrencias if o.elemento.startswith("N99")]


def test_complementar_uma_bitola_acima_e_200_cm_ok(projeto):
    assert _complementar(projeto, 6.3, 400) == []       # ø5 → ø6,3: uma bitola acima


def test_complementar_duas_bitolas_acima(projeto):
    oc = _complementar(projeto, 8.0, 400)              # ø5 → ø8: duas bitolas acima
    assert len(oc) == 1
    assert oc[0].mensagem == "complementar do positivo: ø8 mais de uma bitola acima da básica ø5"


def test_complementar_curto(projeto):
    oc = _complementar(projeto, 6.3, 190)
    assert len(oc) == 1 and oc[0].mensagem == "complementar do positivo: 190 cm, abaixo de 200 cm"


# --- FR-LAJ-14 faixas de 200 cm ou mais -------------------------------------------------------------------------------

def test_faixa_estreita_e_a_do_vao_inteiro(projeto):
    """A L1 da Cobertura tem 4,85 m de vão livre em y: 7 barras c/15 (1,05 m) alertam; 14 (2,10 m) não."""
    oc = [o for o in _itens(copy.deepcopy(projeto))["FR-LAJ-14"].ocorrencias if "Cobertura" in o.elemento]
    assert not oc                                      # na Cobertura cada faixa cobre o vão inteiro
    _complementar(projeto, 6.3, 400, quantidade=7)
    oc = [o for o in _itens(projeto)["FR-LAJ-14"].ocorrencias if o.elemento.startswith("N99")]
    assert [o.mensagem for o in oc] == ["faixa de 105 cm, abaixo de 200 cm: juntar com a vizinha"]


def test_faixa_do_negativo_usa_o_vao_ao_longo_da_viga(projeto):
    """Na L1 da Cobertura (eixos 4,50 × 5,00 m; vigas de 15 cm), uma faixa de negativo de borda sobre a viga do lado
    x0 (barras em x) corre em y: vão livre 5,00 − 0,15 = 4,85 m. Com 8 barras c/20 (1,60 m) alerta; se a laje encolhe
    em x para 1,50 m o vão em y não muda e o alerta continua."""
    e = projeto.edificios[0]
    doc, negs = _negativos(projeto, "Cobertura")
    l1 = next(la for la in _pav(e, "Cobertura").lajes if la.nome == "L1")
    alvo = next(o for o in negs if doc.aplicacao["papeis"][o.id][:3:2] == [l1.id, "x0"])
    alvo.ferro.faixa = [alvo.ferro.faixa[0], alvo.ferro.faixa[1], 0.20, 8]
    alvo.ferro.marca = 98
    for d in cl.plantas_de_lajes(e)[_pav(e, "Cobertura").id].values():
        for r in d.aplicacao["lajes_3d"]:
            if r["id"] == l1.id:
                r["x1"] = r["x0"] + 1.50

    def alerta():
        return [o.mensagem for o in _itens(projeto)["FR-LAJ-14"].ocorrencias if o.elemento.startswith("N98")]
    assert alerta() == ["faixa de 160 cm, abaixo de 200 cm: juntar com a vizinha"]


def test_complementar_em_laje_com_furo_fica_na_observacao(projeto):
    """A L4 do Térreo e a L6 do Tipo têm furo: os positivos delas não entram na FR-LAJ-13 e a observação diz quantas
    lajes ficaram à mão."""
    it = _itens(projeto)["FR-LAJ-13"]
    assert "2 lajes com furo ou abertura conferidas à mão" in it.observacao


def test_plantas_antigas_misturadas_aparecem(projeto):
    """Se só o Tipo tem planta sem os papéis, os outros pavimentos conferem e a observação nomeia o Tipo."""
    e = projeto.edificios[0]
    for doc in cl.plantas_de_lajes(e)[_pav(e, "Tipo").id].values():
        doc.aplicacao.pop("papeis")
    it = _itens(projeto)
    for k in (12, 13, 14, 15, 16, 17):
        assert it[f"FR-LAJ-{k}"].situacao != cf.NAO_VERIFICAVEL
        assert it[f"FR-LAJ-{k}"].observacao.endswith(
            "pavimentos com planta sem o papel das barras, não conferidos (gerar de novo): Tipo")
    assert not any("Tipo" in o.elemento for o in it["FR-LAJ-14"].ocorrencias)


def test_faixa_de_2_10_m_ok(projeto):
    _complementar(projeto, 6.3, 400, quantidade=14)
    assert not [o for o in _itens(projeto)["FR-LAJ-14"].ocorrencias if o.elemento.startswith("N99")]


def test_faixa_junto_do_furo_fica_a_mao(projeto):
    """No Térreo a L4 tem furo: as faixas que param nele ou o ladeiam (105 cm) não alertam e entram no resumo."""
    e = projeto.edificios[0]
    for pav in e.pavimentos:
        if pav.nome != "Térreo":
            for doc in cl.plantas_de_lajes(e).get(pav.id, {}).values():
                doc.aplicacao["papeis"] = {}
    it = _itens(projeto)["FR-LAJ-14"]
    assert it.situacao == cf.OK
    assert "faixas junto de furo ou abertura conferidas à mão" in it.observacao


# --- FR-LAJ-15 comprimento mínimo do negativo (D-1062: só aviso) -----------------------------------------------------

def _negativos(projeto, nome):
    e = projeto.edificios[0]
    doc = _planta(e, nome, cl.SUPERIOR)
    return doc, _com_papel(doc, (dm.NEGATIVA_BORDA, dm.NEGATIVA_CONTINUIDADE))


@pytest.mark.parametrize("pav, c, alerta", [("Cobertura", 149, True), ("Cobertura", 150, False),
                                            ("Térreo", 199, True), ("Térreo", 200, False)])
def test_negativo_minimo_torre_150_embasamento_200(projeto, pav, c, alerta):
    """Cobertura = torre (150 cm); Térreo = embasamento (200 cm, tipo largo do corte; hipótese da D-1168)."""
    _doc, negs = _negativos(projeto, pav)
    alvo = negs[0]
    alvo.ferro.comprimento_cm = c
    oc = [o for o in _itens(projeto)["FR-LAJ-15"].ocorrencias if o.elemento.startswith(f"N{alvo.ferro.marca} ")
          and pav in o.elemento]
    assert bool(oc) is alerta
    if alerta:
        minimo = 150 if pav == "Cobertura" else 200
        base = "torre" if pav == "Cobertura" else "embasamento"
        assert oc[0].mensagem == f"negativo de {c} cm, abaixo de {minimo} cm ({base}); só aviso (D-1062)"


def test_negativo_sobre_viga_larga_nao_entra(projeto):
    """Com o limite de bw em 12 cm, as vigas de 15 e 20 cm do exemplo saem da regra."""
    e = projeto.edificios[0]
    projeto.criterios.append(Criterio("lajes_conferencia_negativo_bw_max", 0.12, "edifício", e.id))
    _doc, negs = _negativos(projeto, "Cobertura")
    for o in negs:
        o.ferro.comprimento_cm = 100
    it = _itens(projeto)["FR-LAJ-15"]
    assert it.situacao == cf.OK and it.observacao == "nenhum negativo sobre viga estreita"


def test_negativo_de_continuidade_entra(projeto):
    """O negativo de continuidade (gravado sem lado) também confere: com todos em 140 cm na Cobertura (torre, vigas de
    15 cm), alertam."""
    doc, _ = _negativos(projeto, "Cobertura")
    cont = _com_papel(doc, (dm.NEGATIVA_CONTINUIDADE,))
    assert cont and all(doc.aplicacao["papeis"][o.id][2] == "" for o in cont)
    for o in cont:
        o.ferro.comprimento_cm = 140
    marcas = {o.ferro.marca for o in cont}
    oc = [o for o in _itens(projeto)["FR-LAJ-15"].ocorrencias if "Cobertura" in o.elemento]
    assert {int(o.elemento.split()[0][1:]) for o in oc} >= marcas
    assert all(o.mensagem == "negativo de 140 cm, abaixo de 150 cm (torre); só aviso (D-1062)" for o in oc)


# --- FR-LAJ-16 negativo sobre pilar -----------------------------------------------------------------------------------

def test_negativo_sobre_pilar_abaixo_de_8(projeto):
    doc, negs = _negativos(projeto, "Cobertura")
    alvo = negs[0]
    doc.aplicacao["papeis"][alvo.id][1] = dm.NEGATIVA_PILAR
    alvo.ferro.bitola = 6.3
    oc = _itens(projeto)["FR-LAJ-16"].ocorrencias
    assert [o.mensagem for o in oc] == ["negativo sobre pilar de ø6,3, abaixo de ø8"]
    alvo.ferro.bitola = 8.0
    assert _itens(projeto)["FR-LAJ-16"].situacao == cf.OK


# --- FR-LAJ-17 garagem ------------------------------------------------------------------------------------------------

def test_garagem_com_o_5_alerta(projeto):
    e = projeto.edificios[0]
    _pav(e, "Cobertura").tipo = "Garagem"
    oc = _itens(projeto)["FR-LAJ-17"].ocorrencias
    assert oc and all("Cobertura" in o.elemento for o in oc)
    assert all(o.mensagem == "positivo de ø5 em área de veículos, abaixo de ø6,3" for o in oc)


def test_edificio_garagem_vale_para_todos_os_pavimentos(projeto):
    e = projeto.edificios[0]
    e.uso = "Garagem e estacionamento"
    oc = _itens(projeto)["FR-LAJ-17"].ocorrencias
    assert {o.elemento.split(" (")[1].split(" - ")[0] for o in oc} == {"Térreo", "Tipo", "Cobertura"}


# --- FR-LAJ-09 casa de máquinas ---------------------------------------------------------------------------------------

def test_casa_de_maquinas_sem_malha_em_cima(projeto):
    """O Reservatório vira casa de máquinas: o positivo ø6,3 c/15 (2,08 cm²/m) não chega a 12,27 e não há malha em
    cima de face a face."""
    e = projeto.edificios[0]
    _pav(e, "Reservatório").tipo = "Casa de Máquinas"
    it = _itens(projeto)["FR-LAJ-09"]
    assert it.situacao == cf.ALERTA
    assert [o.mensagem for o in it.ocorrencias] == [
        "casa de máquinas sem malha de 12,27 cm²/m de face a face: embaixo em x, embaixo em y, em cima em x, "
        "em cima em y"]


def _malha_na_casa_de_maquinas(projeto, quantidade):
    """O Reservatório vira casa de máquinas e as barras das duas plantas viram uma faixa de ø12,5 c/10 em cada
    direção, corrida de face a face, com `quantidade` barras."""
    from estructo.desenho.ferro_desenho import Ferro
    from estructo.desenho.documento import ObjetoDesenho
    e = projeto.edificios[0]
    pav = _pav(e, "Reservatório")
    pav.tipo = "Casa de Máquinas"
    for face, doc in cl.plantas_de_lajes(e)[pav.id].items():
        laje = next(iter(cl._lajes_do_doc(doc).values()))
        x0, y0, x1, y1 = laje["x0"], laje["y0"], laje["x1"], laje["y1"]
        doc.objetos = [o for o in doc.objetos if getattr(o, "ferro", None) is None]
        papel = dm.POSITIVA_2D if face == cl.INFERIOR else dm.NEGATIVA_BORDA
        retas = ([(x0, (y0 + y1) / 2), (x1, (y0 + y1) / 2)], [((x0 + x1) / 2, y0), ((x0 + x1) / 2, y1)])
        for k, pts in enumerate(retas):
            ob = ObjetoDesenho(nivel=220, ferro=Ferro(pontos=pts, bitola=12.5, marca=k + 1,
                                                       faixa=[pts[0], pts[1], 0.10, quantidade]))
            doc.objetos.append(ob)
            doc.aplicacao["papeis"][ob.id] = [laje["id"], papel, "x0"]
    return _itens(projeto)["FR-LAJ-09"]


def test_casa_de_maquinas_com_malha_dupla_ok(projeto):
    """Com 50 barras ø12,5 c/10 (5,00 m ≥ 0,8 × vão livre) nas duas faces e direções, o item fica OK."""
    it = _malha_na_casa_de_maquinas(projeto, 50)
    assert it.situacao == cf.OK, it.ocorrencias
    assert it.observacao.startswith("1 laje de casa de máquinas com malha dupla")


def test_casa_de_maquinas_com_faixa_estreita_alerta(projeto):
    """Uma faixa de 10 barras c/10 (1,00 m) não arma a laje de 5 × 5,5 m inteira: as quatro malhas faltam."""
    it = _malha_na_casa_de_maquinas(projeto, 10)
    assert it.situacao == cf.ALERTA
    assert it.ocorrencias[0].mensagem.endswith("embaixo em x, embaixo em y, em cima em x, em cima em y")
