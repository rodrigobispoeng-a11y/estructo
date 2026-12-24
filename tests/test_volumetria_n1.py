"""N.1: objetos de volumetria no domínio (PLANEJAMENTO 15.4).

Oráculos calculados à mão neste arquivo, independentes do código:
- Caixa 2 × 3 × 4: V = 24 m³. Girada 30°: meia-largura em x = 1·cos 30° + 1,5·sen 30° = 0,866025 + 0,75 = 1,616025;
  em y = 1·sen 30° + 1,5·cos 30° = 0,5 + 1,299038 = 1,799038.
- Cilindro r = 0,5, H = 2: V = π·0,25·2 = 1,570796. Na malha de n lados o círculo vira o polígono regular inscrito,
  de área n/2·r²·sen(2π/n) (n = 48: 24·0,25·0,130526 = 0,783157; ×2 = 1,566314).
- Cone R = 1, H = 3: V = π·1·3/3 = π. Tronco R = 2, r = 1, H = 3: V = π·3/3·(4 + 2 + 1) = 7π.
- Extrusão em L [(0,0),(3,0),(3,1),(1,1),(1,2),(0,2)]: A = 3·1 + 1·1 = 4 m²; H = 2,5 → V = 10 m³.
- Revolução do retângulo r ∈ [1, 2], z ∈ [0, 1]: volta inteira = anel π·(2² − 1²)·1 = 3π; meia volta = 1,5π.
  Revolução do triângulo (0,0), (1,0), (0,1): cone de raio 1 e altura 1, V = π/3.
"""
import copy
import math

import pytest

from estructo.geometria import volumetria as gv
from estructo.modelo import Obra, Projeto, adicionar_edificio
from estructo.modelo import comandos as cmd
from estructo.modelo import volumetria as vol
from estructo.modelo.volumetria import ObjetoVolumetria
from tests.test_elementos_fisicos import _modelo, _pav

APROX = dict(rel=1e-9, abs=1e-9)
L_CONTORNO = [(0.0, 0.0), (3.0, 0.0), (3.0, 1.0), (1.0, 1.0), (1.0, 2.0), (0.0, 2.0)]
ANEL = [(1.0, 0.0), (2.0, 0.0), (2.0, 1.0), (1.0, 1.0)]


@pytest.fixture
def ctx():
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    e = adicionar_edificio(proj, _modelo())
    return proj, e, cmd.Historico(proj)


# --- volume exato -----------------------------------------------------------------------------
@pytest.mark.parametrize("obj, esperado", [
    (ObjetoVolumetria(tipo="Caixa", largura=2, profundidade=3, altura=4), 24.0),
    (ObjetoVolumetria(tipo="Cilindro", raio=0.5, altura=2), 1.5707963267948966),
    (ObjetoVolumetria(tipo="Cone", raio=1, raio_topo=0, altura=3), math.pi),
    (ObjetoVolumetria(tipo="Cone", raio=2, raio_topo=1, altura=3), 7 * math.pi),
    (ObjetoVolumetria(tipo="Extrusão", contorno=L_CONTORNO, altura=2.5), 10.0),
    (ObjetoVolumetria(tipo="Revolução", perfil=ANEL), 3 * math.pi),
    (ObjetoVolumetria(tipo="Revolução", perfil=ANEL, angulo_revolucao=math.pi), 1.5 * math.pi),
    (ObjetoVolumetria(tipo="Revolução", perfil=[(0, 0), (1, 0), (0, 1)]), math.pi / 3),
    (ObjetoVolumetria(tipo="Revolução", perfil=[(0, 1), (1, 0), (0, 0)]), math.pi / 3),   # sentido horário
])
def test_volume_exato(obj, esperado):
    assert gv.volume(obj) == pytest.approx(esperado, **APROX)


# --- caixa envolvente exata --------------------------------------------------------------------
def test_caixa_alinhada_com_cota():
    obj = ObjetoVolumetria(tipo="Caixa", origem=(10.0, 5.0), largura=2, profundidade=3, altura=4, cota_base=0.5)
    assert gv.caixa_envolvente(obj, cota_piso=3.0) == pytest.approx((9.0, 3.5, 3.5, 11.0, 6.5, 7.5), **APROX)


def test_caixa_girada_30():
    obj = ObjetoVolumetria(tipo="Caixa", largura=2, profundidade=3, altura=4, angulo=math.radians(30))
    ex, ey = 1.6160254037844386, 1.7990381056766580
    assert gv.caixa_envolvente(obj) == pytest.approx((-ex, -ey, 0.0, ex, ey, 4.0), **APROX)


def test_caixa_do_cone_usa_o_maior_raio():
    obj = ObjetoVolumetria(tipo="Cone", origem=(1.0, 1.0), raio=0.5, raio_topo=2.0, altura=1.0)
    assert gv.caixa_envolvente(obj) == pytest.approx((-1.0, -1.0, 0.0, 3.0, 3.0, 1.0), **APROX)


def test_caixa_da_extrusao_girada_90():
    # girar 90°: (x, y) → (−y, x); o L vai para x ∈ [−2, 0], y ∈ [0, 3]; origem (1, 1) soma
    obj = ObjetoVolumetria(tipo="Extrusão", origem=(1.0, 1.0), contorno=L_CONTORNO, altura=2.5,
                           angulo=math.pi / 2)
    assert gv.caixa_envolvente(obj) == pytest.approx((-1.0, 1.0, 0.0, 1.0, 4.0, 2.5), **APROX)


def test_caixa_da_revolucao_parcial():
    # meia volta de 0 a π: x ∈ [−2, 2], y ∈ [0, 2]; z do perfil
    meia = ObjetoVolumetria(tipo="Revolução", perfil=ANEL, angulo_revolucao=math.pi)
    assert gv.caixa_envolvente(meia) == pytest.approx((-2.0, 0.0, 0.0, 2.0, 2.0, 1.0), **APROX)
    # um quarto de π/4 a 3π/4: x ∈ [−2·cos 45°, 2·cos 45°] = ±1,414214; y de 1·sen 45° = 0,707107 até 2
    quarto = ObjetoVolumetria(tipo="Revolução", perfil=ANEL, angulo_revolucao=math.pi / 2, angulo=math.pi / 4)
    s = math.sqrt(2) / 2
    assert gv.caixa_envolvente(quarto) == pytest.approx((-2 * s, s, 0.0, 2 * s, 2.0, 1.0), **APROX)


# --- malha do 3D fechada e orientada para fora ----------------------------------------------------
@pytest.mark.parametrize("obj, esperado", [
    (ObjetoVolumetria(tipo="Caixa", largura=2, profundidade=3, altura=4, angulo=0.3, origem=(5, -2)), 24.0),
    (ObjetoVolumetria(tipo="Extrusão", contorno=L_CONTORNO, altura=2.5, origem=(3, 3)), 10.0),
    # n = 48: polígono regular inscrito, área n/2·r²·sen(2π/n)
    (ObjetoVolumetria(tipo="Cilindro", raio=0.5, altura=2), 24 * 0.25 * math.sin(2 * math.pi / 48) * 2),
    (ObjetoVolumetria(tipo="Cone", raio=1, raio_topo=0, altura=3), 24 * math.sin(2 * math.pi / 48) * 3 / 3),
    (ObjetoVolumetria(tipo="Revolução", perfil=ANEL), 24 * math.sin(2 * math.pi / 48) * 3),
    # meia volta em 24 passos de π/24: cada fatia é ½·(2² − 1²)·sen(π/24)·1
    (ObjetoVolumetria(tipo="Revolução", perfil=ANEL, angulo_revolucao=math.pi), 12 * math.sin(math.pi / 24) * 3),
])
def test_malha_fechada_volume_positivo(obj, esperado):
    vert, faces = gv.malha(obj, cota_piso=7.0)
    assert gv.volume_da_malha(vert, faces) == pytest.approx(esperado, rel=1e-9)
    arestas = {}
    for f in faces:                                 # malha fechada: cada aresta orientada aparece uma vez em
        for a, b in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0])):   # cada sentido
            arestas[(a, b)] = arestas.get((a, b), 0) + 1
    assert all(arestas.get((b, a), 0) == n for (a, b), n in arestas.items() if vert[a] != vert[b])


def test_malha_tronco_de_cone():
    # tronco R = 2, r = 1, H = 3 com polígonos inscritos: V = H/3·(A1 + √(A1·A2) + A2), A = n/2·r²·sen(2π/n)
    k = 24 * math.sin(2 * math.pi / 48)
    a1, a2 = k * 4, k * 1
    obj = ObjetoVolumetria(tipo="Cone", raio=2, raio_topo=1, altura=3)
    assert gv.volume_da_malha(*gv.malha(obj)) == pytest.approx(3 / 3 * (a1 + math.sqrt(a1 * a2) + a2), rel=1e-9)


def test_projecao_em_planta():
    caixa = ObjetoVolumetria(tipo="Caixa", origem=(1.0, 2.0), largura=2, profundidade=1)
    assert gv.projecao_planta(caixa) == [[(0.0, 1.5), (2.0, 1.5), (2.0, 2.5), (0.0, 2.5)]]
    anel = gv.projecao_planta(ObjetoVolumetria(tipo="Revolução", perfil=ANEL), n=8)
    assert len(anel) == 2 and [round(math.hypot(*p), 9) for p in anel[0]] == [2.0] * 8
    meia = gv.projecao_planta(ObjetoVolumetria(tipo="Revolução", perfil=[(0, 0), (1, 0), (0, 1)],
                                               angulo_revolucao=math.pi), n=8)
    assert meia[0][-1] == (0.0, 0.0) and meia[0][0] == pytest.approx((1.0, 0.0))


# --- validação --------------------------------------------------------------------------------
def test_validacao():
    assert vol.problemas_volumetria(ObjetoVolumetria()) == []
    campos = lambda o: {c for c, _ in vol.problemas_volumetria(o)}   # noqa: E731
    assert campos(ObjetoVolumetria(altura=0)) == {"altura"}
    assert campos(ObjetoVolumetria(tipo="Esfera")) == {"tipo"}
    assert campos(ObjetoVolumetria(tipo="Extrusão", contorno=[(0, 0), (1, 1), (0, 1), (1, 0)])) == {"contorno"}
    assert campos(ObjetoVolumetria(tipo="Revolução", perfil=[(-1, 0), (1, 0), (0, 1)])) == {"perfil"}
    assert campos(ObjetoVolumetria(tipo="Revolução", perfil=ANEL, angulo_revolucao=7.0)) == {"angulo_revolucao"}
    assert campos(ObjetoVolumetria(tipo="Cone", raio_topo=-0.1)) == {"raio_topo"}
    assert campos(ObjetoVolumetria(material="Ouro", cor="vermelho", opacidade=1.5)) == {"material", "cor",
                                                                                         "opacidade"}
    assert campos(ObjetoVolumetria(atributos={"": "x"})) == {"atributos"}
    msg = dict(vol.problemas_volumetria(ObjetoVolumetria(classe_ifc="IfcColumn")))["classe_ifc"]
    assert "estrutural" in msg
    assert campos(ObjetoVolumetria(classe_ifc="IfcQualquer")) == {"classe_ifc"}


# --- comandos de domínio ------------------------------------------------------------------------
def test_criar_alterar_apagar_desfazer(ctx):
    proj, e, h = ctx
    tipo = _pav(e, "Tipo")
    antes = copy.deepcopy(e)
    dif = h.executar(vol.criar_volumetria(e, tipo.id, "Caixa", origem=[1, 2], largura=2, profundidade=3, altura=4,
                                          atributos={"Uso": "Caixa d'água"}))
    obj = tipo.volumetria[0]
    assert dif.criados[0].tipo == "ObjetoVolumetria" and obj.nome == "VOL1" and obj.origem == (1, 2)
    h.executar(vol.criar_volumetria(e, tipo.id, "Cilindro", raio=0.3, altura=1))
    assert [o.nome for o in tipo.volumetria] == ["VOL1", "VOL2"]
    h.executar(vol.alterar_volumetria(e, obj.id, altura=5.0, classe_ifc="IfcFurnishingElement"))
    assert gv.volume(obj) == pytest.approx(30.0) and obj.revisao == proj.revisao
    with pytest.raises(cmd.ComandoRecusado, match="estrutural"):
        h.executar(vol.alterar_volumetria(e, obj.id, classe_ifc="IfcBeam"))
    h.executar(vol.apagar_volumetria(e, obj.id))
    assert [o.nome for o in tipo.volumetria] == ["VOL2"]
    for _ in range(4):
        h.desfazer()
    assert e == antes


def test_comando_recusa_dado_invalido(ctx):
    _, e, h = ctx
    tipo = _pav(e, "Tipo")
    with pytest.raises(cmd.ComandoRecusado, match="altura"):
        vol.criar_volumetria(e, tipo.id, "Caixa", altura=-1)
    with pytest.raises(cmd.ComandoRecusado, match="desconhecidos"):
        vol.criar_volumetria(e, tipo.id, "Caixa", peso=10)
    with pytest.raises(cmd.ComandoRecusado, match="não existe"):
        vol.criar_volumetria(e, "x", "Caixa")
    pilar = e.pilares[0]
    with pytest.raises(cmd.ComandoRecusado, match="não é objeto de volumetria"):
        vol.apagar_volumetria(e, pilar.id)
    assert set(vol.COMANDOS) == {"criar_volumetria", "alterar_volumetria", "apagar_volumetria",
                                 "desagrupar_volumetria",                    # N.4c3
                                 "combinar_volumetria", "separar_volumetria"}   # N.5


def test_nome_repetido_na_planta_e_erro(ctx):
    _, e, h = ctx
    tipo = _pav(e, "Tipo")
    h.executar(vol.criar_volumetria(e, tipo.id, "Caixa", nome="Reservatório"))
    with pytest.raises(cmd.ComandoRecusado, match="repetido"):
        h.executar(vol.criar_volumetria(e, tipo.id, "Caixa", nome="Reservatório"))


# --- arquivo de projeto -----------------------------------------------------------------------
def test_salvar_e_abrir(ctx, tmp_path):
    from estructo.modelo import arquivo, arquivo_provisorio
    proj, e, h = ctx
    tipo = _pav(e, "Tipo")
    h.executar(vol.criar_volumetria(e, tipo.id, "Extrusão", contorno=L_CONTORNO, altura=2.5, origem=(1, 1),
                                    material="Vidro", opacidade=0.4, atributos={"Fabricante": "X"}))
    h.executar(vol.criar_volumetria(e, tipo.id, "Revolução", perfil=ANEL, angulo_revolucao=math.pi))
    volta = arquivo_provisorio.de_dicionario(arquivo_provisorio.para_dicionario(proj))
    assert volta.edificios[0] == e
    caminho = arquivo.salvar(proj, tmp_path / "p.estr")
    aberto = arquivo.abrir(caminho)
    pav = next(p for p in aberto.edificios[0].pavimentos if p.id == tipo.id)
    assert pav.volumetria == tipo.volumetria
    assert pav.volumetria[0].contorno[1] == (3.0, 0.0) and pav.volumetria[0].origem == (1, 1)


def test_arquivo_recusa_campo_desconhecido(ctx):
    from estructo.modelo import arquivo_provisorio
    proj, e, h = ctx
    tipo = _pav(e, "Tipo")
    h.executar(vol.criar_volumetria(e, tipo.id, "Caixa"))
    dados = arquivo_provisorio.para_dicionario(proj)
    pav = next(p for p in dados["projeto"]["edificios"][0]["pavimentos"] if p["id"] == tipo.id)
    pav["volumetria"][0]["peso"] = 1.0
    with pytest.raises(arquivo_provisorio.ArquivoInvalido, match="volumetria"):
        arquivo_provisorio.de_dicionario(dados)


# --- fora do cálculo (15.4: o processamento ignora os objetos de volumetria) ------------------------
def test_processamento_e_revisoes_ignoram_volumetria(ctx):
    from estructo import processamento
    from estructo.modelo import revisoes
    proj, e, h = ctx
    tipo = _pav(e, "Tipo")
    assin, hash0 = processamento.assinaturas(e), revisoes.calcular_hash(proj, e)
    h.executar(vol.criar_volumetria(e, tipo.id, "Caixa", largura=5, profundidade=5, altura=3))
    assert processamento.assinaturas(e) == assin
    assert revisoes.calcular_hash(proj, e) == hash0
    from estructo.geometria.solidos import solidos_do_edificio
    assert tipo.volumetria[0].id not in solidos_do_edificio(e)          # nada de prisma estrutural
    from estructo.modelo.elementos import elementos_fisicos
    assert all(x.id != tipo.volumetria[0].id for x in elementos_fisicos(e))


def test_template_nao_leva_volumetria(ctx):
    from estructo.modelo.template_edificio import do_projeto
    proj, e, h = ctx
    tipo = _pav(e, "Tipo")
    h.executar(vol.criar_volumetria(e, tipo.id, "Caixa"))
    assert all(not p.volumetria for p in do_projeto(proj, e).edificio.pavimentos)
