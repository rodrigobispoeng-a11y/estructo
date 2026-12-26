"""Item 8.28: validação da CORTINA em balanço com exemplos completos de livro (diferença < 2 %).

Cada exemplo é montado como um PROJETO com um trecho CORTINA (`project.validate`) e passa pela API
pública que a análise usa (`cortina.verificacao.calcular_base` / `verificar_cortina`: ficha adotada
com o s real do trecho, esforços) e pelos diagramas de `cortina.pressoes.pressoes_trecho`. Os
valores publicados foram copiados das fontes (lidas nesta sessão, URLs abaixo) ANTES de rodar o
código; nunca foram ajustados para o código passar. Tolerância: 2 % (CLAUDE.md; ESPECIFICACAO,
"Critério de pronto"). [C] = conta à mão escrita aqui, independente do código.

Convenções da cortina (D-83, D-86, D-87): z = profundidade a partir do topo do terreno contido,
para baixo; fundo de projeto z = H; ficha D medida do fundo; pressão líquida > 0 empurra para a
escavação; M > 0 traciona a face do lado contido; kN, m, kPa.

ADAPTAÇÕES COMUNS (as fontes são de estaca-prancha, parede contínua, por metro): o trecho é uma
JUSTAPOSTA D 0,60, s 0,60 m num alinhamento de 6,00 m (10 vãos, s real = s informado = 0,60): na
JUSTAPOSTA as larguras de cálculo são s nos dois lados (D-68, D-70), o problema por estaca é o
problema por metro × s, e os valores por metro (÷ s) são os da parede contínua (propriedade
provada em tests/test_cortina_largura.py). Hipóteses fixadas nos Critérios do trecho para
reproduzir as das fontes: empuxo ativo de Rankine (`method` 'Rankine'), passivo de Rankine
(`delta_passivo` 'rankine', δ = 0), SEM sobreescavação (`sobreescavacao` False), sem pressão
mínima de fluido equivalente (`mefp` False), sem sobrecarga salvo onde a fonte a dá, método da
ficha e forma de segurança da fonte (`metodo_ficha`, `seguranca`, `Fp`, `gamma_ficha`). O resto
fica no padrão do app. Registro das adaptações: docs/DUVIDAS.md, D-137.

=================================================================================================
EXEMPLO 1 — [MUR] Murthy, V. N. S., *Geotechnical Engineering: Principles and Practices of Soil
Mechanics and Foundation Engineering* (Marcel Dekker, 2003), cap. 20 "Sheet Pile Walls and Braced
Cuts", Example 20.1, p. 892–894 (método rigoroso, 20.4 Case 1, eq. 20.4 a 20.8). PDF lido:
http://ndl.ethernet.edu.et/bitstream/123456789/87892/8/sheet%20pile%20walls%20and%20cofferdam.pdf
(o mesmo livro do [MUR] cap. 11 da validação 1.0.0).
  Dados: H = 6 m, areia seca γ = 17 kN/m³, φ' = 30°, sem água, sem sobrecarga.
  Publicado: Ka = 1/3; Kp = 3; K = Kp − Ka = 2,67; pa = γHKa = 34 kN/m²;
             y0 = pa/(γK) = 0,75 m (ponto de pressão nula abaixo do fundo);
             Pa = ½·34·6 + ½·34·0,75 = 102 + 12,75 = 114,75 kN/m ("or say 115");
             p'p = γHKp + γy0K = 340 kN/m² (pressão invertida no ponto O);
             ȳ = 286,9/115 = 2,50 m (braço de Pa acima de O);
             D0⁴ + 7,49D0³ − 20,3D0² − 189,9D0 − 310,4 = 0 → D0 ≈ 5,3 m; D = D0 + y0 = 6,05 m;
             "Increasing D by 40 %": D (design) = 1,4 × 6,05 = 8,47 m;
             cortante nulo a y'0 = √(2Pa/(γK)) = 2,25 m abaixo de O;
             Mmax = 115(2,50 + 2,25) − (1/6)(2,25)³·17·2,67 = 546,3 − 86,2 = 460 kN·m/m.
  [C] conferência: K = 8/3 → y0 = 34/(17·8/3) = 0,75 exato; momento de Pa em O = 102·2,75 +
  12,75·0,5 = 286,875 → ȳ = 2,5 exato. Quártica com os coeficientes exatos (A1 = 340/45,333 = 7,5;
  A2 = 8·114,75/45,333 = 20,25; A3 = 6·114,75·(2·2,5·45,333 + 340)/45,333² = 189,84; A4 =
  114,75·(6·2,5·340 + 4·114,75)/45,333² = 310,40): L4 = 5,2750 (f(5,27) = −4,3; f(5,30) = +20,2)
  → D = 6,0250 m; o livro arredonda D0 por tentativas a 5,3 (D 6,05: +0,4 %).
  Mmax com Pa = 114,75 (o livro usa 115): 114,75·4,75 − 45,333·2,25³/6 = 545,06 − 86,06 = 459,0.
  MAPEAMENTO: "aumentar D em 40 %" = `seguranca` 'gamma_ficha', `gamma_ficha` 1,4 (D = γ·D(Fp = 1),
  D-66); método completo com transição linear (`metodo_ficha` 'completo'; é o diagrama de Murthy
  Fig. 20.6 e de Das). Com γ na ficha o equilíbrio é o de Fp = 1 → Mk = Mmax do livro (D-67).

=================================================================================================
EXEMPLO 2 — [MUR] mesmo livro, Example 20.4 (p. 903–905) e Example 20.5 (p. 905–906): areia
sobre argila (20.5, Case 2 e Case 3, eqs. 20.21 a 20.27).
  20.4 — Dados: areia acima do fundo (H = 6 m, γ = 17, φ' = 30°, c = 0); abaixo do fundo, argila
  c = 35 kN/m² (qu = 70), φ = 0, γ = 17; sem água.
  Publicado: pa = 34 (de 20.1); Pa = ½·34·6 = 102 kN/m; ȳ = H/3 = 2 m;
             p = 2qu − γH = 2·2·35 − 17·6 = 38 kN/m² (pressão líquida constante abaixo do fundo);
             C1 = 38; C2 = −2Pa = −204; C3 = −Pa(Pa + 12c·ȳ)/(γH + 2c) = −558,63;
             38D² − 204D − 558,63 = 0 → D ≈ 7,37 m; D (design) = 1,4·7,37 = 10,3 m;
             cortante nulo a y0 = 2,66 m abaixo do fundo (impresso; [C] Pa/p = 102/38 = 2,684);
             Mmax = 475,32 − 134,44 = 340,9 kN·m/m.
  Pressão invertida no pé (p. 899, Case 2): p' = 2qu + γH = 4c + γH = 140 + 102 = 242 kN/m².
  [C] D = (204 + √(204² + 4·38·558,63))/76 = (204 + 355,71)/76 = 7,365 m;
  Mmax = 102·(2 + 2,684) − 38·2,684²/2 = 477,76 − 136,88 = 340,9 (o y0 impresso, 2,66, é um
  arredondamento: o Mmax é estacionário em y0 e não muda).
  20.5 — Dados: os de 20.4 com o NA a h1 = 2,5 m do topo, igual dos dois lados ("water table above
  the dredge line"); γsat = 17 (o solo acima do NA "remains saturated"); γb = 17 − 9,81 = 7,19.
  Publicado: p1 = 17·2,5/3 = 14,17 kN/m²; pa = 14,17 + 7,19·3,5/3 = 22,56 kN/m²;
             Pa = 17,71 + 49,6 + 14,7 = 82 kN/m; ȳ = 180,69/82 = 2,20 m;
             C1 = 2qu − (γh1 + γb·h2) = 140 − 67,67 = 72,3; C2 = −164; C3 = −599;
             72,3D² − 164D − 599 = 0 → D ≈ 4,23 m; D (design) = 1,4·4,23 = 5,92 m.
  MAPEAMENTO: argila φ = 0, c = cu → camada c' = 35, φ' = 0 (Ka = Kp = 1, aceito pelo cálculo,
  D-87 hip. 3); `coesao_ativo` LIGADO (o livro usa σa = σv − 2c dos dois lados; o padrão do app
  despreza c' no ativo, D-86 — mais conservador); `mefp` desligado; γ na ficha 1,4 como em 20.1.
  γw: o livro usa 9,81 (o app, 10 — D-29); como a água é igual dos dois lados, só γ' entra:
  o teste roda com `empuxo.GAMMA_W` = 9,81 (monkeypatch, como os testes do 4.2 passam gamma_w).
  DIFERENÇA DE HIPÓTESE no 20.5 (não é erro do app; conciliação abaixo, D-137): o livro admite
  ativo NEGATIVO (tração, σ'v − 2c < 0) do lado escavado no pé — p' = 4c + (γh1 + γb·h2) =
  207,67 — e do lado contido logo abaixo do fundo (67,67 − 70 = −2,33). O app zera o ativo onde
  ele seria de tração (`pressoes._sem_tracao`, D-86): no pé (σ'v,e = 7,19·D = 30 < 2c = 70) a
  pressão invertida fica 67,67 + 7,19D + 70 em vez de 207,67 e, no contido, o ativo é zero até
  y1 = 2,335/7,19 = 0,325 m abaixo do fundo. Resultado: ficha MAIOR que a do livro
  (conservadora). Por isso, no 20.5, comparam-se com 2 % só as grandezas com a mesma hipótese (p1,
  pa, Pa, ȳ, p) e a ficha é conciliada: a MESMA equação escrita à mão reproduz o 4,23 do livro com
  a hipótese do livro e dá o valor do app com a hipótese do app. No 20.4 a diferença não aparece
  (σ'v,e = 17·7,37 = 125 > 70 no pé; σa,contido = 32 + 17y > 0).

=================================================================================================
EXEMPLO 3 — [GEN] El Gendy, M. & El Gendy, M., *Sheet Pile Wall by the Program GEO Tools*
(GEOTEC Software, Canadá, 2022), cap. 5, 5.5.2 "Example 1: Cantilever sheet pile in sand with the
absence of water table" (p. 5-16 a 5-19) e 5.5.3 "Example 2: Cantilever sheet pile in sand with
surcharge" (p. 5-25 a 5-28) — cálculo À MÃO publicado (conferido com o programa no próprio livro).
PDF lido: https://geotecsoftware.com/jdownloads/Books/5-Sheet%20Pile%20Wall.pdf
  Método: o de Blum simplificado (momentos em torno de o, "the point of application of the force
  representing the net passive resistance below the rotation point"), passivo /Fs com Fs = 2,0 e
  "factor of safety for penetration depth = 20 %".
  Ex. 1 — Dados: h = 3 m, areia seca γ = 18, φ' = 30°, c = 0, Fs = 2, sem sobrecarga.
    Publicado: ka = 1/3; kp = 3; kp/Fs = 1,5; ea = 18 + 6d; ep = 27d;
               3,5d³ − 9d² − 27d − 27 = 0 → d = 4,61 m; d (+20 %) = 1,2 × 4,61 = 5,53 m;
               L = h + d = 8,53 m; cortante nulo a y = 2,68 m abaixo do fundo (10,5y² − 18y − 27
               = 0); Ma = 182,81; Mp = −86,18; Mmax = 96,63 kN·m/m.
  Ex. 2 — Dados: os do Ex. 1 com q = 4,5 kN/m² no terreno contido.
    Publicado: ea1 = 1,5; 3,5d³ − 9,75d² − 31,5d − 33,75 = 0 → d = 4,98 m; d = 1,2 × 4,98 =
               5,98 m; L = 8,98 m; y = 2,89 m (10,5y² − 19,5y − 31,5 = 0); Ma = 230,36;
               Mp = −108,62; Mmax = 121,74 kN·m/m.
  [C] Ex. 1: f(4,61) = 342,91 − 191,27 − 124,47 − 27 = +0,17 (raiz 4,6087); y = (18 + √(324 +
  1134))/21 = (18 + 38,184)/21 = 2,6754. Ex. 2: y = (19,5 + √(380,25 + 1323))/21 = 2,8939.
  MAPEAMENTO: `metodo_ficha` 'blum' (fator 1,2 de Blum, pé = H + 1,2·(z0 − H), D-88: sem
  sobreescavação o 20 % é sobre d = z0 − H, exatamente o do livro); `seguranca` 'Fp', `Fp` 2,0.
  Mk do app (D-67) = maior entre o equilíbrio de projeto (Fp = 2, o do livro) e o de passivo pleno;
  aqui governa o de Fp = 2.

=================================================================================================
EXEMPLO 4 (complementar) — [DAS-6] Das, B. M., *Principles of Foundation Engineering*, 6ª ed.
(Thomson, 2007; ISBN 0-495-08246-5), cap. 9, Example 9.1 (p. 419), areia com NA no aterro.
A página do livro NÃO foi consultada: dados e números tirados da reprodução em Python do FOSSEE
(IIT Bombay), *Python Textbook Companion*, "Chapter09: Sheet Pile Walls", Ex9.1:Pg-419,
https://tbc-python.fossee.in/convert-notebook/Principles_Of_Foundation_Engineering_by_B_M_Das/Chapter09_2.ipynb
(livro identificado em https://tbc-python.fossee.in/book-details/417/).
  Dados: L1 = 10 ft (do topo ao NA), L2 = 20 ft (do NA ao fundo), γ = 0,12 kip/ft³ (seco), γsat =
  0,1294 kip/ft³, γw = 0,0624 kip/ft³ (γ' = 0,067), φ' = 40°; NA no mesmo nível dos dois lados
  (as pressões d'água se anulam, como no livro); comprimento total = L1 + L2 + 1,3·D.
  Do livro (copiados na reprodução, não recalculados por ela): z̄ = 12,1 ft; quártica
  L4⁴ + 41,7L4³ − 270,5L4² − 13363L4 − 106863 = 0 (coeficientes A1..A4 do livro).
  Impressos pela reprodução: L3 = 1,88 ft; P = 9,96 kip/ft; D = 1,88 + L4 = 21,68 ft (raiz da
  quártica do livro); comprimento total = 58,19 ft; S = 70,06 in³/ft com σall = 30 ksi →
  Mmax = S·σall/12 = 70,06·30/12 = 175,15 kip·ft/ft (Mmax = P(z̄ + z') − ½γ'(Kp − Ka)z'³/3).
  Errata da reprodução (não usada): σ5 impressa 12,67 usa γ em vez de γ' no termo de L3; o livro
  (A1 = 41,7 = σ5/(γ'(Kp − Ka)) → σ5 ≈ 12,24) e o app usam γ'.
  Unidades: o app trabalha em SI; os dados são convertidos (1 ft = 0,3048 m; 1 kip/ft³ =
  157,0875 kN/m³; 1 kip/ft = 14,5939 kN/m; 1 kip·ft/ft = 4,44822 kN·m/m) e os resultados voltam a
  ft e kip; γw = 0,0624 kip/ft³ = 9,80226 kN/m³ por monkeypatch (água igual dos dois lados: só γ'
  entra). MAPEAMENTO: 'gamma_ficha' com γ = 1,3 ("increase by 30 %"), método completo.
"""
import pytest
from scipy.optimize import brentq

from estructo.fundacoes.cortinas.motor import empuxo as E
from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR
from estructo.fundacoes.cortinas.motor.cortina import verificacao as VE

LIVRO = 0.02          # 2 % (CLAUDE.md; ESPECIFICACAO, critério de pronto)
REL = 1e-6            # conferências exatas [C]
S_EST = 0.60          # JUSTAPOSTA D 0,60 / s 0,60 (adaptação comum, ver cabeçalho)

FT = 0.3048                       # m
PCF_K = 157.0875                  # kN/m³ por kip/ft³
KIPFT = 4.4482216 / FT            # kN/m por kip/ft = 14,5939
KIPFT_FT = 4.4482216              # kN·m/m por kip·ft/ft


def _projeto(H, soil=None, camadas=None, criterios=None, na=None, L=6.0):
    """Projeto de um trecho CORTINA JUSTAPOSTA D 0,60 / s 0,60 num alinhamento de L m (s real =
    s informado com L/0,60 inteiro). `na` = profundidade do NA a partir do topo, igual dos dois
    lados (lado escavado inundado até a mesma cota, como nas fontes)."""
    h_solo = sum(k['thickness'] for k in camadas) if camadas else H
    s = P.new_segment('T1', wall_height=h_solo)
    s['typology'] = 'CORTINA'
    s['soil'].update(dict(q=0., delta=0., beta=0., c=0.), **(soil or {}))
    if camadas:
        s['soil']['layers'] = [dict(k) for k in camadas]
    s['criteria']['method'] = 'Rankine'
    # 8.34 (D-146): os livros tiram M do equilíbrio que resolvem (passivo /Fs em El Gendy; Fp = 1
    # com a ficha × γ em Murthy e Das) — é a opção A; critério do livro fixado, oráculos intactos
    cc = dict(sobreescavacao=False, mefp=False, delta_passivo='rankine', coesao_ativo=False,
              origem_Mk_Vk='A')
    cc.update(criterios or {})
    s['criteria']['cortina'].update(cc)
    s['cortina'].update(tipo='JUSTAPOSTA', D=0.60, s=S_EST, H=H)
    if na is not None:
        topo = s['base_level'] + H
        s['cortina'].update(na_contido=topo - na, na_escavado=topo - na)
    proj = dict(schema_version=1, format='MuroCalc', name='oráculos da cortina', author='',
                alignment=dict(vertices=[dict(x=0., y=0.), dict(x=L, y=0.)], closed=False),
                segments=[s])
    return P.validate(proj)


def _analise(proj):
    """API pública da análise do trecho CORTINA: base (geometria com s real, ficha adotada,
    esforços) e a lista geotécnica de checks."""
    b = VE.calcular_base(proj, 0)
    assert not b['erros'], b['erros']
    assert b['s'] == pytest.approx(S_EST, rel=REL)          # s real = informado (10 vãos)
    return b, VE.verificar_cortina(proj, 0, base=b)


def _check(ver, nome):
    ck = [k for k in ver['checks'] if k['verificacao'] == nome]
    assert len(ck) == 1, nome
    return ck[0]


def _por_metro(e):
    """Esforços por metro de parede = por estaca ÷ s (JUSTAPOSTA), conferido."""
    assert e.metro['Mk'] == pytest.approx(e.estaca['Mk'] / S_EST, rel=REL)
    return e.metro


# =============================================================================================
# EXEMPLO 1 — Murthy (2003), Example 20.1
# =============================================================================================
CRIT_MUR = dict(metodo_ficha='completo', seguranca='gamma_ficha', gamma_ficha=1.4)


def _murthy_20_1():
    return _projeto(6., soil=dict(gamma=17., phi=30.), criterios=CRIT_MUR)


def test_murthy_20_1_pressoes():
    """[MUR] Ka, Kp, pa no fundo, ponto de pressão nula y0, Pa e ȳ acima de O, p'p em O."""
    seg = _murthy_20_1()['segments'][0]
    pc = PR.pressoes_trecho(seg)
    assert pc.Ka_camadas[0] == pytest.approx(1 / 3, rel=LIVRO)
    assert pc.Kp_camadas[0] == pytest.approx(3., rel=LIVRO)
    assert pc.Kp_camadas[0] - pc.Ka_camadas[0] == pytest.approx(2.67, rel=LIVRO)
    assert pc.ativo.valor(6.) == pytest.approx(34., rel=LIVRO)
    zO = pc.zero_liquida(1.)
    assert zO - 6. == pytest.approx(0.75, rel=LIVRO)
    liq = pc.liquida(1.)
    Pa = liq.resultante(0., zO)
    assert Pa == pytest.approx(114.75, rel=LIVRO)
    assert zO - liq.centroide(0., zO) == pytest.approx(2.50, rel=LIVRO)
    assert pc.liquida_inversa(1.).valor(zO) == pytest.approx(340., rel=LIVRO)


def test_murthy_20_1_ponta_a_ponta():
    """[MUR] calcular_base/verificar_cortina: D0, D teórica, D de projeto (+40 % → γ 1,4), Mmax
    e a profundidade do cortante nulo. Diferenças: D +0,4 % (o livro arredonda D0 por tentativas)
    e Mmax −0,2 % (o livro usa Pa = 115) — ver o cabeçalho."""
    b, ver = _analise(_murthy_20_1())
    f = b['ficha']
    assert f.metodo_adotado == 'completo' and f.estado == EST.ATENDE
    assert _check(ver, 'Ficha da cortina')['estado'] == EST.ATENDE
    zO = 6. + 0.75
    assert f.D_sem_fator == pytest.approx(6.05, rel=LIVRO)
    assert f.eq_sem_fator.z_pe - zO == pytest.approx(5.3, rel=LIVRO)          # D0
    assert f.D_necessaria == pytest.approx(8.47, rel=LIVRO)
    assert f.D_necessaria == pytest.approx(1.4 * f.D_sem_fator, rel=REL)
    assert f.z_pe == pytest.approx(6. + f.D_necessaria, rel=REL)
    # [C] conferência fina da quártica (coeficientes exatos)
    assert f.D_sem_fator == pytest.approx(6.0250, abs=5e-4)
    e = b['esforcos']
    m = _por_metro(e)
    assert m['Mk'] == pytest.approx(460., rel=LIVRO)
    assert m['Mk'] == pytest.approx(459.0, rel=1e-3)                          # [C] Pa = 114,75
    assert e.z_Mmax - zO == pytest.approx(2.25, rel=LIVRO)                    # y'0 abaixo de O
    assert e.z_Mmax == pytest.approx(6. + 0.75 + 2.25, rel=LIVRO)


# =============================================================================================
# EXEMPLO 2 — Murthy (2003), Examples 20.4 e 20.5 (areia sobre argila)
# =============================================================================================
CRIT_MUR_ARGILA = dict(CRIT_MUR, coesao_ativo=True)


def _camadas(gamma_sat=None):
    return [dict(thickness=6., gamma=17., gamma_sat=gamma_sat, phi=30., c=0.),
            dict(thickness=1., gamma=17., gamma_sat=gamma_sat, phi=0., c=35.)]   # prolongada


def _murthy_20_4():
    return _projeto(6., soil=dict(gamma=17., phi=30.), camadas=_camadas(),
                    criterios=CRIT_MUR_ARGILA)


def test_murthy_20_4_pressoes():
    """[MUR] pa = 34 no fundo; Pa = 102 a ȳ = 2 m acima do fundo; p = 4c − γH = 38 constante
    abaixo do fundo; pressão invertida no pé p' = 4c + γH = 242 (Case 2, p. 899)."""
    seg = _murthy_20_4()['segments'][0]
    pc = PR.pressoes_trecho(seg)
    assert pc.ativo.valor(6., 'acima') == pytest.approx(34., rel=LIVRO)
    liq = pc.liquida(1.)
    assert liq.resultante(0., 6.) == pytest.approx(102., rel=LIVRO)
    assert 6. - liq.centroide(0., 6.) == pytest.approx(2., rel=LIVRO)
    for z in (6.01, 8., 12.):
        assert -liq.valor(z) == pytest.approx(38., rel=LIVRO), z
    assert pc.liquida_inversa(1.).valor(6. + 7.37) == pytest.approx(242., rel=LIVRO)


def test_murthy_20_4_ponta_a_ponta():
    """[MUR] D = 7,37 m; D (design) = 1,4·7,37 = 10,3 m; Mmax = 340,9 kN·m/m a 2,66 m abaixo do
    fundo (impresso; [C] 2,684 — diferença de 0,9 %, ver cabeçalho)."""
    b, ver = _analise(_murthy_20_4())
    f = b['ficha']
    assert f.estado == EST.ATENDE
    assert f.D_sem_fator == pytest.approx(7.37, rel=LIVRO)
    assert f.D_sem_fator == pytest.approx(7.365, abs=2e-3)                    # [C]
    assert f.D_necessaria == pytest.approx(10.3, rel=LIVRO)
    m = _por_metro(b['esforcos'])
    assert m['Mk'] == pytest.approx(340.9, rel=LIVRO)
    assert b['esforcos'].z_Mmax - 6. == pytest.approx(2.66, rel=LIVRO)
    assert b['esforcos'].z_Mmax - 6. == pytest.approx(102. / 38., rel=1e-3)   # [C]


@pytest.fixture
def gamma_w_981(monkeypatch):
    """γw = 9,81 das fontes (o app usa 10, D-29); água igual dos dois lados → só γ' entra."""
    monkeypatch.setattr(E, 'GAMMA_W', 9.81)


def _murthy_20_5():
    return _projeto(6., soil=dict(gamma=17., gamma_sat=17., phi=30.),
                    camadas=_camadas(gamma_sat=17.), criterios=CRIT_MUR_ARGILA, na=2.5)


def test_murthy_20_5_pressoes(gamma_w_981):
    """[MUR] p1 = 14,17 (NA); pa = 22,56 (fundo); Pa = 82; ȳ = 2,20; p = 72,3 abaixo do fundo
    (a partir de y1 = 0,325 m; acima, o app zera o ativo de tração — ver cabeçalho)."""
    seg = _murthy_20_5()['segments'][0]
    pc = PR.pressoes_trecho(seg)
    assert pc.ativo.valor(2.5) == pytest.approx(14.17, rel=LIVRO)
    assert pc.ativo.valor(6., 'acima') == pytest.approx(22.56, rel=LIVRO)
    liq = pc.liquida(1.)
    assert liq.resultante(0., 6.) == pytest.approx(82., rel=LIVRO)
    assert 6. - liq.centroide(0., 6.) == pytest.approx(2.20, rel=LIVRO)
    assert -liq.valor(7.) == pytest.approx(72.3, rel=LIVRO)
    # água igual dos dois lados: anula-se abaixo do fundo
    assert pc.u_contido.valor(9.) == pytest.approx(pc.u_escavado.valor(9.), rel=REL)


def _ficha_argila_mao(Pa, ybar, p6, delta, y1=0., gb=0.):
    """[C] Ficha (do fundo) da argila sob areia pelo método completo com transição linear (Murthy
    eq. 20.16/20.17 ≡ Das), escrita à mão SEM o código do app; y = profundidade abaixo do fundo,
    D = ficha. Acima do fundo: Pa a ȳ. Abaixo: p_sup = −p6 constante, salvo nos primeiros y1 m,
    onde o ativo do lado contido é zero (hipótese do app): p_sup = −(2c + γb·y) = −p6 + gb·(y1 − y)
    (com p6 = 2c + γb·y1). delta(D) = pressão invertida no pé − p_sup no pé.
    ΣH: F + Δh/2 = 0; ΣM(pé): M + Δh²/6 = 0 → g(D) = M + 2F²/(3Δ) = 0."""
    def F(D):
        a = min(D, y1)
        f1 = -p6 * a + gb * (y1 * a - a * a / 2)          # ∫0^a (−p6 + gb·(y1 − y)) dy
        return Pa + f1 - p6 * max(D - y1, 0.)

    def M(D):
        a = min(D, y1)
        # ∫0^a (−p6 + gb·(y1 − y))·(D − y) dy
        m1 = -p6 * (D * a - a * a / 2) + gb * (y1 * D * a - (y1 + D) * a * a / 2 + a ** 3 / 3)
        r = max(D - y1, 0.)
        return Pa * (D + ybar) + m1 - p6 * r * r / 2

    g = lambda D: M(D) + 2 * F(D) ** 2 / (3 * delta(D))
    return brentq(g, 0.5, 30.)


def test_murthy_20_5_ficha_conciliacao(gamma_w_981):
    """[MUR] D = 4,23 m e D (design) = 5,92 m do livro × app (hipótese diferente no ativo de
    tração — cabeçalho e D-137).
    [C] Com a hipótese do LIVRO (p6 = 72,33 constante; Δ = p' + p6 = (67,665 + 140) + 72,335 =
    280 = 8c), a equação à mão dá 4,23 (reproduz o livro: valida a equação).
    Com a hipótese do APP (ativo de tração zerado): σ'v(fundo) = 17·2,5 + 7,19·3,5 = 67,665;
    contido: σa = máx(0; 67,665 + 7,19y − 70) → zero até y1 = 2,335/7,19 = 0,32476 m; escavado no
    pé: máx(0; 7,19D − 70) = 0 (D < 9,74) → p_inv(pé) = 67,665 + 7,19D + 70;
    p_sup = −(70 + 7,19y) até y1 e −72,335 depois; Δ = 137,665 + 7,19D + 72,335 = 210 + 7,19D.
    A ficha do app é MAIOR (a favor da segurança) e igual à da equação à mão com essas hipóteses."""
    seg = _murthy_20_5()
    b, _ = _analise(seg)
    f = b['ficha']
    Pa = 0.5 * 17 * 2.5 * 2.5 / 3 + 17 * 2.5 / 3 * 3.5 + 0.5 * 7.19 * 3.5 * 3.5 / 3   # 81,9915
    mom = (0.5 * 17 * 2.5 * 2.5 / 3 * (3.5 + 2.5 / 3) + 17 * 2.5 / 3 * 3.5 * 1.75
           + 0.5 * 7.19 * 3.5 * 3.5 / 3 * 3.5 / 3)
    ybar = mom / Pa
    assert (Pa, ybar) == pytest.approx((82., 2.20), rel=LIVRO)
    sv = 17 * 2.5 + 7.19 * 3.5                                                   # 67,665
    # hipótese do livro → 4,23
    D_livro = _ficha_argila_mao(Pa, ybar, 140. - sv, lambda D: 280.)
    assert D_livro == pytest.approx(4.23, rel=LIVRO)
    assert 1.4 * D_livro == pytest.approx(5.92, rel=LIVRO)
    # hipótese do app → ficha maior, igual à do código
    y1 = (70. - sv) / 7.19
    D_app = _ficha_argila_mao(Pa, ybar, 72.335, lambda D: 210. + 7.19 * D, y1=y1, gb=7.19)
    assert f.D_sem_fator == pytest.approx(D_app, rel=1e-4)
    assert f.D_necessaria == pytest.approx(1.4 * D_app, rel=1e-4)
    assert f.D_sem_fator > 4.23 * (1 + LIVRO)                    # conservador, fora dos 2 %


# =============================================================================================
# EXEMPLO 3 — El Gendy & El Gendy (2022), GEO Tools, Examples 1 e 2 (Blum, Fs = 2, +20 %)
# =============================================================================================
CRIT_GEN = dict(metodo_ficha='blum', seguranca='Fp', Fp=2.0)


@pytest.mark.parametrize('q, d, d20, L, y, Mmax', [
    (0., 4.61, 5.53, 8.53, 2.68, 96.63),           # Example 1, p. 5-16 a 5-19
    (4.5, 4.98, 5.98, 8.98, 2.89, 121.74),         # Example 2, p. 5-25 a 5-28
])
def test_el_gendy_blum_ponta_a_ponta(q, d, d20, L, y, Mmax):
    """[GEN] Blum com passivo /2: d = z0 − H (ponto o), d +20 % (ficha), L = h + d, cortante nulo
    a y abaixo do fundo e Mmax."""
    proj = _projeto(3., soil=dict(gamma=18., phi=30., q=q), criterios=CRIT_GEN)
    seg = proj['segments'][0]
    pc = PR.pressoes_trecho(seg)
    # ea = q·ka + 18·z/3; ep = 27·(z − 3) (passivo /Fs)
    assert pc.ativo.valor(0.) == pytest.approx(q / 3, abs=1e-9)
    assert pc.ativo.valor(4.) == pytest.approx(q / 3 + 18 + 6 * 1., rel=LIVRO)
    assert pc.passivo_reduzido(2.).valor(4.) == pytest.approx(27., rel=LIVRO)
    b, ver = _analise(proj)
    f = b['ficha']
    assert f.metodo_adotado == 'blum'
    assert f.eq.t0 == pytest.approx(d, rel=LIVRO)
    assert f.z0 - 3. == pytest.approx(d, rel=LIVRO)
    assert f.D_necessaria == pytest.approx(d20, rel=LIVRO)
    assert f.z_pe == pytest.approx(L, rel=LIVRO)
    assert _check(ver, 'Ficha da cortina')['estado'] == EST.ATENDE
    e = b['esforcos']
    m = _por_metro(e)
    assert m['Mk'] == pytest.approx(Mmax, rel=LIVRO)
    assert e.z_Mmax - 3. == pytest.approx(y, rel=LIVRO)
    assert e.caso_M == 'projeto'                       # governa o equilíbrio com Fp = 2 (D-67)


# =============================================================================================
# EXEMPLO 4 (complementar) — Das, 6ª ed., Example 9.1, via FOSSEE
# =============================================================================================
@pytest.fixture
def gamma_w_das(monkeypatch):
    monkeypatch.setattr(E, 'GAMMA_W', 0.0624 * PCF_K)        # 9,80226 kN/m³


def test_das_9_1_fossee(gamma_w_das):
    """[DAS-6] L3, P, z̄, D teórica (raiz da quártica do livro), comprimento total com +30 % e Mmax,
    em unidades inglesas (conversão no teste)."""
    H = 30. * FT
    proj = _projeto(H, soil=dict(gamma=0.12 * PCF_K, gamma_sat=0.1294 * PCF_K, phi=40.),
                    criterios=dict(metodo_ficha='completo', seguranca='gamma_ficha',
                                   gamma_ficha=1.3),
                    na=10. * FT)
    seg = proj['segments'][0]
    pc = PR.pressoes_trecho(seg)
    zE = pc.zero_liquida(1.)
    assert (zE - H) / FT == pytest.approx(1.88, rel=LIVRO)                   # L3
    liq = pc.liquida(1.)
    assert liq.resultante(0., zE) / KIPFT == pytest.approx(9.96, rel=LIVRO)  # P
    assert (zE - liq.centroide(0., zE)) / FT == pytest.approx(12.1, rel=LIVRO)
    # [C] a raiz da quártica do livro (só os coeficientes impressos) = 19,80 → D = 21,68 ft
    L4 = brentq(lambda x: x ** 4 + 41.7 * x ** 3 - 270.5 * x ** 2 - 13363 * x - 106863, 5., 40.)
    assert 1.88 + L4 == pytest.approx(21.68, abs=5e-3)
    b, ver = _analise(proj)
    f = b['ficha']
    assert f.D_sem_fator / FT == pytest.approx(21.68, rel=LIVRO)
    assert f.z_pe / FT == pytest.approx(58.19, rel=LIVRO)                     # L1 + L2 + 1,3·D
    m = _por_metro(b['esforcos'])
    assert m['Mk'] / KIPFT_FT == pytest.approx(70.06 * 30. / 12., rel=LIVRO)  # 175,15
