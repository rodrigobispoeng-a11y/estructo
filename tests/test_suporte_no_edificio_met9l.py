"""MET.9l: a chapa do suporte das terças com os esforços do pórtico (D-3324).

Oráculos: a estática, à mão. A terça biapoiada entrega a cada apoio metade da carga dela, decomposta na água; a soma do que todos os suportes levam é
o peso e a carga lançados; e a flexão da chapa é força vezes braço. As contas da chapa têm os oráculos da MET.9j."""
import math
from types import SimpleNamespace

import numpy as np
import pytest

from estructo.aco import relatorio as rl
from estructo.aco import suportes_do_edificio as sd
from estructo.aco import verificacao_edificio as ve
from estructo.analitico import aco as aan
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from tests.test_macros_metalicas_met20d import _galpao, _por, _superiores, _tesoura
from tests.test_nos_e_barras_met20g import _b, _vazio
from tests.test_terca_continua_edificio_met9g import UE, _criterio

VAO, RAMPA = 6.0, math.atan(0.2)
G, Q = 0.40, 1.00                            # kN/m


def _nas_vigas(vaos=2, continua=False, viga="W 200 × 26,6"):
    """Vigas I com 20 % de inclinação a cada 6 m e uma linha de terças na metade delas, com a alma perpendicular à água."""
    p, e = _vazio()
    for k in range(vaos + 1):
        y = VAO * k
        for x, z in ((0.0, 4.0), (6.0, 5.2)):
            _b(e, (x, y, 0.0), (x, y, z), perfil="HP 250 × 62,0", funcao=bm.PILAR)
        _b(e, (0.0, y, 4.0), (6.0, y, 5.2), perfil=viga, funcao="Viga de cobertura").nome = f"VC{k + 1}"
    linhas = [(0.0, VAO * vaos)] if continua else [(VAO * k, VAO * k + VAO) for k in range(vaos)]
    pontas = {"transpasses": tuple((VAO * k, 0.6, 0.6) for k in range(1, vaos))} if continua else {}
    for k, (a, b) in enumerate(linhas):
        _b(e, (3.0, a, 4.6), (3.0, b, 4.6), perfil=UE, funcao="Terça", articulada_inicio=True, articulada_fim=True, angulo=-RAMPA,
           carga_permanente=G, carga_variavel=Q, **pontas).nome = f"T{k + 1}"
    return p, e


def _verificador(p, e):
    return ve.Verificador(p, e, pdm.portico_resolvido(p, e))


def _nos(p, e):
    v = _verificador(p, e)
    return v, sorted(sd._Leitor(v).nos(), key=lambda n: n.tercas[0].nome)


def _carga(v, i, metros, perfis=1.0):
    """kN para baixo na combinação `i`: o peso do perfil e as duas cargas de `metros` de terça."""
    f = dict(v.ultimas[i].parcelas)
    return metros * (f.get("PP", 0.0) * perfis * aan.peso_por_metro(UE) + f.get("Permanente", 0.0) * G + f.get("Variável", 0.0) * Q)


# --- forças ---------------------------------------------------------------------------------------------------------
def test_metade_da_carga_da_biapoiada_decomposta_na_agua():
    """Na ponta, um suporte com uma terça; no meio, um com as duas, uma de cada lado do centro da chapa."""
    p, e = _nas_vigas()
    v, nos = _nos(p, e)
    assert sorted(len(n.pontas) for n in nos) == [1, 1, 2]
    for n in nos:
        assert n.viga is not None and n.viga.nome == "W 200 × 26,6" and not n.na_ponta
        for i in range(len(v.ultimas)):
            r = _carga(v, i, VAO / 2)
            for j in range(len(n.pontas)):
                p_, t, a = n.forcas[i, j]
                assert p_ == pytest.approx(r * math.cos(RAMPA), rel=0.02)
                assert abs(t) == pytest.approx(r * math.sin(RAMPA), rel=0.02)
                assert abs(a) < 0.02 * r
    meio = next(n for n in nos if len(n.pontas) == 2)
    assert sorted(q.x for q in meio.pontas) == pytest.approx([-0.045, 0.045])          # 40 mm até a ponta da terça e 5 mm até o meio da chapa
    # as duas empurram a chapa para o mesmo lado, a da descida da água
    assert np.sign(meio.forcas[0, 0, 1]) == np.sign(meio.forcas[0, 1, 1])


def test_a_soma_dos_suportes_e_a_carga_do_telhado():
    """Tesouras, terças contínuas e correntes, algumas inclinadas: o que todos os suportes levam é vertical e igual ao que está sobre eles."""
    p, e = _galpao()
    t = _tesoura(e)
    tercas = _por(e, cj.TERCAS, base=_superiores(t), apoio=cj.COM_TRANSPASSE, perfil=UE, permanente=0.1, variavel=0.25)
    _por(e, cj.CORRENTES, base=tercas.barras.values())
    v = _verificador(p, e)
    leitor = sd._Leitor(v)
    nos = leitor.nos()
    lancadas = [b for b in e.barras_metalicas if b.funcao == "Terça"]
    assert len(nos) == 4 * len(lancadas)
    correntes = [b for b in e.barras_metalicas if b.funcao == bm.CORRENTE]
    assert correntes
    for i in (0, len(v.ultimas) - 1):
        f = dict(v.ultimas[i].parcelas)
        assert not any(n.startswith("Vento") for n in f)
        soma = np.zeros(3)
        for n in nos:
            x, largura, altura = n.eixos
            soma += -n.forcas[i, 0, 0] * altura + n.forcas[i, 0, 1] * largura + n.forcas[i, 0, 2] * x
        peso = sum(f.get("PP", 0.0) * (bm.massa(b) * 9.80665e-3) for b in (*lancadas, *correntes))
        peso += sum(math.dist(b.inicio, b.fim) * (f.get("Permanente", 0.0) * b.carga_permanente + f.get("Variável", 0.0) * b.carga_variavel) for b in lancadas)
        assert -soma[2] == pytest.approx(peso, rel=0.01)
        assert np.abs(soma[:2]).max() < 0.01 * peso


def test_variavel_em_vaos_alternados():
    """Tirar a carga variável de um vão da contínua alivia a soma dos três suportes no que estava nele, na direção da carga."""
    p, e = _nas_vigas(continua=True)
    v, nos = _nos(p, e)
    base, nomes = len(v._nomes) + len(v._nomes_locais), nos[0].nomes
    assert len(nos) == 3 and len(nomes) > base and all(n.nomes == nomes for n in nos)
    for i in range(base, len(nomes)):
        antes = next(k for k in range(base) if nomes[i].startswith(nomes[k] + ", "))
        muda = sum(n.forcas[i, 0] - n.forcas[antes, 0] for n in nos)
        saiu = dict(v.ultimas[antes].parcelas)["Variável"] * Q * VAO
        lado = np.sign(sum(n.forcas[antes, 0, 1] for n in nos))
        assert muda == pytest.approx([-saiu * math.cos(RAMPA), -lado * saiu * math.sin(RAMPA), 0.0], rel=1e-3, abs=1e-6)


# --- resultado ------------------------------------------------------------------------------------------------------
def test_flexao_da_chapa_a_mao():
    """Suporte da ponta, com a terça biapoiada: a força ao longo da viga na mesa de cima, 10 mm + 200 mm acima da solda, mais a excentricidade da alma."""
    p, e = _nas_vigas(1)
    _criterio(p, "metalicas_suporte_chapa", "12,50 mm")
    v = _verificador(p, e)
    s, = v.resultado().suportes
    assert s.quantos == 2 and s.perfil.endswith("× 12,5 mm") and s.perfil.startswith("Chapa 100 × ")
    r = max(_carga(v, i, VAO / 2) for i in range(len(v.ultimas)))
    m = r * math.sin(RAMPA) * 0.210 + r * math.cos(RAMPA) * (0.0125 + 0.00265) / 2
    q = next(x for x in s.verificacoes if x.nome == "Chapa do suporte")
    passos = {x.simbolo: x.valor for x in q.passos}
    assert passos["M fora do plano"] == pytest.approx(m, rel=0.03)
    assert passos["Mrd fora do plano"] == pytest.approx(0.100 * 0.0125 ** 2 / 4 * 250e3 / 1.10, rel=1e-3)
    assert sd.st.ALMA in {x.nome for x in s.verificacoes}                                           # a viga I que recebe também entra


def test_a_chapa_automatica_e_a_menor_que_passa():
    p, e = _nas_vigas()
    _criterio(p, "metalicas_suporte_nervura", "Sem nervura")
    escolhida = {s.perfil.split(" × ")[-1] for s in _verificador(p, e).resultado().suportes}
    assert len(escolhida) == 1
    nomes = [n for n, _t in sd.CHAPAS_DO_SUPORTE]
    k = next(i for i, (_n, t) in enumerate(sd.CHAPAS_DO_SUPORTE) if f"{1000 * t:.2f}".rstrip("0").rstrip(".").replace(".", ",") + " mm" in escolhida)
    assert k > 0
    _criterio(p, "metalicas_suporte_chapa", nomes[k])
    assert all(s.ok for s in _verificador(p, e).resultado().suportes)
    _criterio(p, "metalicas_suporte_chapa", nomes[k - 1])
    r = _verificador(p, e).resultado()
    assert r.suportes_a_ver and not {s.nome for s in r.suportes_a_ver} & {q.nome for q in r.reprovados}
    # Central e relatórios
    erro, = [a for a in rl.avisos_dos_perfis(p, e, r) if a.mensagem.startswith("Suportes de")]
    assert erro.codigo == rl.NAO_ATENDE and erro.elemento_id in {b.id for b in e.barras_metalicas if b.funcao == "Terça"}
    assert "suportes das terças com pendência" in rl.mensagem(r)
    ctx = SimpleNamespace(projeto=None, edificio=e, resultado=SimpleNamespace(metalicas=r))
    assert "Suportes das terças" in rl.pagina(ctx)
    for b in e.barras_metalicas:
        assert ("Suportes de" in rl.pagina_do_elemento(ctx, b.id)) == (b.funcao == "Terça")


def test_chapa_mais_grossa_que_nao_cabe_fica_na_ultima_que_coube(monkeypatch):
    p, e = _nas_vigas()
    _criterio(p, "metalicas_suporte_nervura", "Sem nervura")
    original = sd._verificar

    def so_finas(n, t, folga, nervura):
        if t > 0.007:
            raise sd.NaoPrevisto("não cabe")
        return original(n, t, folga, nervura)
    monkeypatch.setattr(sd, "_verificar", so_finas)
    suportes = _verificador(p, e).resultado().suportes
    assert suportes and all(s.perfil.endswith("× 6,3 mm") and s.verificado for s in suportes)


def test_sem_verificar():
    """Pelo critério da chapa ou pelo do parafuso; e as terças de perfil I não têm chapa de suporte."""
    p, e = _nas_vigas(continua=True)
    assert _verificador(p, e).resultado().suportes
    _criterio(p, "metalicas_suporte_chapa", "Não verificar")
    r = _verificador(p, e).resultado()
    assert not r.suportes and any("chapa do suporte" in a for q in r.perfis if q.nome == "T1" for a in q.avisos)
    _criterio(p, "metalicas_suporte_chapa", "Automática")
    _criterio(p, "metalicas_terca_parafuso", "Não verificar")
    assert not _verificador(p, e).resultado().suportes
    p, e = _nas_vigas()
    for b in e.barras_metalicas:
        if b.funcao == "Terça":
            b.perfil = "W 150 × 13,0"                                                     # a de perfil I apoia pela mesa, sem chapa (MET.9y)
    s = _verificador(p, e).resultado().suportes
    assert s and all("parafuso" in x.perfil and x.verificado for x in s)


def test_um_resultado_por_macro():
    """Cada macro de terças com a espessura dela, e o suporte apontado é o de uma das terças."""
    p, e = _galpao()
    t = _tesoura(e)
    tercas = _por(e, cj.TERCAS, base=_superiores(t), apoio=cj.BIAPOIADAS, perfil=UE)
    s = _verificador(p, e).resultado().suportes
    assert {x.nome for x in s} == {f"Suportes de {tercas.nome}"}
    assert sum(x.quantos for x in s) == 4 * len(tercas.barras) // 3
    assert all(set(x.banzos) | {x.elemento_id} <= set(tercas.barras.values()) for x in s)
    assert any("só são verificadas na viga I de pé" in a for x in s for a in x.avisos)             # o banzo da tesoura não é I


# --- casos especiais ------------------------------------------------------------------------------------------------
def test_terca_que_nao_pode_ser_verificada_nao_para_as_outras_pecas():
    """O transpasse curto: a terça e os suportes dela saem com o motivo, e o resto do edifício continua verificado."""
    p, e = _nas_vigas(continua=True)
    t = next(b for b in e.barras_metalicas if b.nome == "T1")
    t.transpasses = ((VAO, 0.2, 0.2),)
    r = _verificador(p, e).resultado()
    s, = r.suportes
    assert "1,5 vez a altura" in s.motivo and s.quantos == 3 and not s.ok
    assert all(q.verificado for q in r.perfis if q.nome.startswith("VC"))
    aviso, = [a for a in rl.avisos_dos_perfis(p, e, r) if a.mensagem.startswith("Suportes de")]
    assert aviso.codigo == rl.NAO_VERIFICADO
    # terça dobrada e laminada no mesmo suporte
    p, e = _nas_vigas()
    next(b for b in e.barras_metalicas if b.nome == "T2").perfil = "W 150 × 13,0"
    s = _verificador(p, e).resultado().suportes                      # o do meio não; o da ponta de cada uma, sim (o da I desde a MET.9y)
    assert sorted((x.quantos, x.verificado) for x in s) == [(1, False), (1, True), (1, True)]


def test_tres_tercas_no_mesmo_no_saem_com_o_motivo():
    p, e = _nas_vigas()
    _b(e, (7.0, 8.0, 0.0), (7.0, 8.0, 4.6), perfil="HP 250 × 62,0", funcao=bm.PILAR)
    _b(e, (3.0, VAO, 4.6), (7.0, 8.0, 4.6), perfil=UE, funcao="Terça", articulada_inicio=True, articulada_fim=True, carga_permanente=G).nome = "T3"
    ruins = [s for s in _verificador(p, e).resultado().suportes if not s.verificado]
    assert [s.quantos for s in ruins] == [1] and "mais de duas" in ruins[0].motivo and len({ruins[0].elemento_id, *ruins[0].banzos}) == 3


@pytest.mark.parametrize("x, perto", [(0.10, True), (0.30, False), (3.0, False), (5.9, True)])
def test_suporte_perto_da_ponta_da_viga(x, perto):
    """5.7.2 e 5.7.3: a menos da altura da W 200 × 26,6 (207 mm) da extremidade, a mesa e a alma dela resistem menos."""
    p, e = _nas_vigas()
    for b in e.barras_metalicas:
        if b.funcao == "Terça":
            b.inicio, b.fim = ((x, q[1], 4.0 + 0.2 * x) for q in (b.inicio, b.fim))
    _v, nos = _nos(p, e)
    assert len(nos) == 3 and all(n.na_ponta is perto for n in nos)


def test_duas_continuas_emendadas_no_suporte_alternam_as_duas():
    """Com linhas iguais dos dois lados, cada ponta no suporte da emenda leva o mesmo que a ponta de fora, também nos vãos alternados."""
    p, e = _nas_vigas(4, continua=True)
    t = next(b for b in e.barras_metalicas if b.nome == "T1")
    t.fim, t.transpasses = (3.0, 2 * VAO, 4.6), ((VAO, 0.6, 0.6),)
    _b(e, (3.0, 2 * VAO, 4.6), (3.0, 4 * VAO, 4.6), perfil=UE, funcao="Terça", articulada_inicio=True, articulada_fim=True, angulo=-RAMPA,
       carga_permanente=G, carga_variavel=Q, transpasses=((VAO, 0.6, 0.6),)).nome = "T2"
    _v, nos = _nos(p, e)
    emenda = next(n for n in nos if len(n.pontas) == 2)
    pontas = [n for n in nos if len(n.pontas) == 1 and len(n.pontas[0].perfis) == 1]
    assert len(nos) == 5 and len(pontas) == 2
    fora = max(n.forcas[:, 0, 0].max() for n in pontas)
    assert emenda.forcas[:, :, 0].max(axis=0) == pytest.approx([fora, fora], rel=0.02)
    assert emenda.forcas[:, :, 0].sum(axis=1).max() == pytest.approx(2 * fora, rel=0.02)       # as duas ao mesmo tempo


def test_terca_girada_em_relacao_a_viga():
    p, e = _nas_vigas()
    tercas = [b for b in e.barras_metalicas if b.funcao == "Terça"]
    assert not any("perpendicular" in a for s in _verificador(p, e).resultado().suportes for a in s.avisos)
    for b in tercas:
        b.angulo = 0.0                                                                             # a prumo na viga inclinada
    s = _verificador(p, e).resultado().suportes
    assert s and all(x.verificado and any("não é perpendicular à viga" in a for a in x.avisos) for x in s)
    for b in tercas:
        b.angulo = math.pi / 2
    s = _verificador(p, e).resultado().suportes
    assert s and all("de pé" in x.motivo for x in s)


def test_vento_e_succao_local_na_mesma_ordem_em_todas_as_pecas():
    """Nas combinações com a sucção local a mais, o que muda em todos os suportes juntos é a força da pressão a mais lançada nas terças."""
    from tools.bench.capturar_met9g import galpao
    p, e, _t = galpao(cj.COM_TRANSPASSE)
    v = _verificador(p, e)
    leitor = sd._Leitor(v)
    nos = leitor.nos()
    n0, locais = len(v._nomes), v._nomes_locais
    assert locais and all(len(n.nomes) >= n0 + len(locais) for n in nos)

    def total(i):
        soma = np.zeros(3)
        for n in nos:
            x, largura, altura = n.eixos
            for q in range(len(n.pontas)):
                soma += -n.forcas[i, q, 0] * altura + n.forcas[i, q, 1] * largura + n.forcas[i, q, 2] * x
        return soma
    # a carga de cada caso local, pelos cortantes das terças: o salto entre as pontas de cada trecho sem apoio
    for j in (0, len(locais) - 1):
        i = v._repetidas[j]
        assert locais[j].startswith(v._nomes[i])
        carga = np.zeros(3)
        for k, peca in enumerate(v.pecas):
            if peca.tipo != "Terça":
                continue
            ests, _x, _b = v._estacoes[k]
            extra = np.tensordot(v._fatores_locais[j], v._em_local[k], axes=(0, 0))
            for b in peca.barras:
                quais = [q for q, est in enumerate(ests) if est.barra == b.id]
                carga += (extra[quais[0], :3] - extra[quais[-1], :3]) @ np.array(leitor.j.eixos[b.id])
        muda = total(n0 + j) - total(i)
        assert np.abs(carga[2]) > 1.0
        assert muda == pytest.approx(carga, abs=0.03 * np.linalg.norm(carga))


def test_linha_simetrica_da_forcas_simetricas():
    """Três vãos iguais: cada apoio leva, no pior arranjo, o mesmo que o espelhado dele."""
    p, e = _nas_vigas(3, continua=True)
    _v, nos = _nos(p, e)
    maiores = {}
    for n in nos:
        maiores.setdefault(len(n.pontas[0].perfis), []).append(n.forcas[:, 0, 0].max())
    assert {k: len(q) for k, q in maiores.items()} == {1: 2, 2: 2}
    for a, b in maiores.values():
        assert a == pytest.approx(b, rel=1e-3)


@pytest.mark.parametrize("rampa", [0.1, 0.7])
def test_alma_de_pe_na_tesoura_e_na_cumeeira(rampa):
    """As diagonais não entram na direção de quem recebe; na cumeeira vale a média das duas águas, por mais íngremes que sejam."""
    if rampa == 0.1:
        p, e = _galpao()
        t = _tesoura(e)
        _por(e, cj.TERCAS, base=_superiores(t), apoio=cj.COM_TRANSPASSE, perfil=UE)
    else:
        p, e = _vazio()
        for y in (0.0, VAO):
            for x in (0.0, 6.0):
                _b(e, (x, y, 0.0), (x, y, 4.0), perfil="HP 250 × 62,0", funcao=bm.PILAR)
                _b(e, (x, y, 4.0), (3.0, y, 4.0 + 3 * rampa), perfil="W 200 × 26,6", funcao="Viga de cobertura")
        _b(e, (3.0, 0.0, 4.0 + 3 * rampa), (3.0, VAO, 4.0 + 3 * rampa), perfil=UE, funcao="Terça", articulada_inicio=True, articulada_fim=True,
           carga_permanente=G)
    s = _verificador(p, e).resultado().suportes
    assert any(x.verificado for x in s) and not any("perpendicular" in a for x in s for a in x.avisos)
    # a única terça sem conta é a do beiral, com as costas para fora da ponta do banzo
    assert all(x.verificado or "além da ponta" in x.motivo for x in s) and (rampa == 0.1 or all(x.verificado for x in s))


def test_a_viga_acaba_na_emenda_com_a_seguinte():
    p, e = _vazio()
    for y in (0.0, VAO):
        for x in (0.0, 6.0, 12.0):
            _b(e, (x, y, 0.0), (x, y, 4.0), perfil="HP 250 × 62,0", funcao=bm.PILAR)
        for x in (0.0, 6.0):
            _b(e, (x, y, 4.0), (x + 6.0, y, 4.0), perfil="W 150 × 13,0", funcao="Viga de cobertura", articulada_inicio=True, articulada_fim=True)
    for x in (3.0, 6.1):
        _b(e, (x, 0.0, 4.0), (x, VAO, 4.0), perfil=UE, funcao="Terça", articulada_inicio=True, articulada_fim=True, carga_permanente=G).nome = f"T{x}"
    _v, nos = _nos(p, e)
    assert {n.tercas[0].nome: n.na_ponta for n in nos} == {"T3.0": False, "T6.1": True} and len(nos) == 4
