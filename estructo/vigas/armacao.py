"""V.6a e V.6b: armação da viga ao longo do eixo a partir do dimensionamento do V.5. Sem Qt.

Regras do detalhamento da viga contínua do VigaCalc (`viga.armacao_continua` e `armacao.py`, decisões D26 e D31 do
app), levadas para a entrada do Estructo (`VigaEntrada`, `ResultadoViga`) sem mudar o cálculo:

- Positivo de cada vão: n barras da seção «Vão k» (As adotada, bitola `phi_long`). Vão até os apoios no mínimo
  1/3 das barras, ou 1/4 quando o momento de um apoio vizinho passa da metade do positivo, e pelo menos 2
  (18.3.2.4 a); com a armadura mínima governando no vão, todas vão (hipótese conservadora: o VigaCalc faz isso só na
  seção que governa a viga). As que chegam ao apoio extremo terminam no cobrimento com gancho calculado; no apoio
  interno, 10φ além da face (18.3.2.4 b e c). As demais são cortadas: o trecho onde Md passa da capacidade das que vão
  aos apoios, deslocado de aℓ do vão para cada lado (a decalagem do 18.3.2.3.1), mais ℓb (o VigaCalc usa o ℓb básico,
  maior que o ℓb,nec: a favor da segurança). Capacidade de k de n barras: MRd·k/n, com o MRd da seção pelo arranjo
  real (17.2.2, `flexao.verificar`). Se essa capacidade já cobre o vão, todas vão aos apoios. Se o arranjo real
  (camadas a mais baixam o d estimado no V.5) não resiste a |Md|, entra mais uma barra até resistir, no máximo o dobro.
- Negativo de cada apoio: a metade das barras (pelo menos 2) longa, onde Md < 0; o resto curto, onde |Md| passa da
  capacidade das longas; os dois trechos deslocados do maior aℓ dos vãos vizinhos (como no VigaCalc) e mais ℓb. Se as
  longas já cobrem o apoio (armadura mínima governando), todas são longas. No lado de fora de um apoio extremo, as
  barras terminam no cobrimento com o gancho calculado; na ponta livre do balanço, com o gancho mínimo.
  Com o critério `vigas_negativo_escalonado` (D-1735), a longa de bitola grossa fica só onde a decalada passa do MRd
  do mesmo número de barras de bitola menor, e as pontas seguem com a menor, emendadas por traspasse
  (`_escalonar_negativos`).
- Cobertura e reforço (V.6b): em cada ponto da envoltória decalada, nas duas faces, o MRd das n barras que passam
  ali pelo arranjo real em camadas (`capacidade`; não a soma linear MRd·k/n do VigaCalc, que superestima quando as
  camadas a mais baixam o d) tem de cobrir o momento (`descobertos`). Onde não cobre (segundo pico de sinal trocado,
  como gravidade e vento, positivo no balanço), entram k barras de reforço até o MRd das n + k chegar ao momento, no
  trecho descoberto mais ℓb para cada lado; o que ainda sobra (As′, cujo MRd aqui é só o das tracionadas, ou barras
  que não cabem) vira aviso por trecho (`cobertura`).
- Ancoragem no apoio extremo (18.3.2.4.1): no positivo, Rst = (aℓ/d)·Vd e As,calc = Rst/fyd; no negativo, a As da
  seção. ℓb,nec = α·ℓb·As,calc/As,ef ≥ máx(0,3ℓb; 10φ; 100 mm) com α = 0,7 (gancho, 9.4.2.5), ℓb = φ/4·fyd/fbd ≥ 25φ
  (9.4.2.4), fbd = η1·η2·η3·fctd (9.3.2.1, `concreto.ancoragem`); a perna do gancho completa o que o trecho reto no
  apoio (t − c) não alcança, com a perna mínima a 90° 8φ + D/2 + φ (9.4.2.3, pino da Tabela 9.1) e no máximo h − 2c;
  o trecho reto a partir da face fica ≥ máx(r + 5,5φ; 6 cm) (18.3.2.4.1). Aderência (9.3.1): boa até 30 cm acima da
  face inferior com h < 60 cm; com h ≥ 60 cm, a mais de 30 cm abaixo da face superior.
- Porta-estribos (2 φ `phi_porta`): embaixo no balanço e no vão sem positivo; em cima fora dos negativos longos, com
  traspasse ℓb. As′ do vão em cima, entre as faces. Pele (17.3.5.2.3) com h > 60 cm, de ponta a ponta.
- Estribos fechados de cada vão entre as faces (no balanço, até o cobrimento da ponta), com o espaçamento do V.5:
  n = ⌈trecho/s⌉ por estribo fechado (ramos/2), medidas externas (bw − 2c) × (h − 2c) e ponta a 135° de
  máx(5φ; 5 cm) + 2,5φ (9.4.6.1).
- Posições: peças iguais (face, bitola, trecho reto e ganchos) com a mesma marca, numeradas de cima para baixo e da
  esquerda para a direita, depois estribos e pele (`ArmacaoViga.numerar`); tabela de ferros e resumo de aço só pelo
  módulo único `desenho.tabela_aco` (`tabela`).

Suspensão (V.6c1): `suspender`, estribos somados aos da cortante (D-293). Cortes da seção (V.6c2): `cortes`. Barras
dobradas de suspensão (V.6c3a, D-294): `suspender`, em `ArmacaoViga.dobradas`. Espaço do As′ e
dos porta-estribos (V.6c3b): papel de cada barra (`BarraViga.papel`); na cobertura, no reforço e na fissuração, as
principais entram no arranjo junto com o As′ e os porta-estribos que passam no ponto, nas posições de menor d
(`arranjo_misto`); o As′ do vão junto a um apoio extremo vai até o cobrimento e faz o papel do porta-estribos, que só
entra fora dele; no corte, um arranjo com todas as barras da face. Ainda não: dobradas da cortante (V.6c3c), furos. Medidas: s em m ao longo do eixo (como a
`VigaEntrada`), comprimentos de peça e ganchos em cm, bitolas em mm, momentos em kN·m.
"""
from __future__ import annotations

from types import SimpleNamespace

import dataclasses
import math
from dataclasses import dataclass, field, replace

from estructo.concreto import ancoragem as anc
from estructo.desenho import ferros
from estructo.desenho import tabela_aco
from estructo.vigas import detalhamento as dt
from estructo.vigas import flexao as fx
from estructo.vigas import parametros as pm
from estructo.vigas import furos as fur
from estructo.vigas.dimensionamento import ResultadoViga, SecaoFlexao, apoio_do_rotulo, extremo, mesa_flexao
from estructo.vigas.entrada import PILAR, ApoioViga, VaoViga

CM = 100.0
TOL = 1e-9
INFERIOR, SUPERIOR, PELE = "inferior", "superior", "pele"
# papel da barra (V.6c3b): principal (entra no MRd), As′, porta-estribos, pele
PRINCIPAL, COMPRIMIDA, PORTA = "principal", "comprimida", "porta"
# barra do canto da face sem continuidade no trecho mais largo da viga de largura variável (pedido do Eng. Rodrigo,
# 18/11/2026, exemplo V40 do escritório: N3); não entra no MRd (a favor da segurança) e ocupa um canto no corte
CANTO = "canto"
ACO_ANCORAGEM = {250.0: "CA-25", 500.0: "CA-50", 600.0: "CA-60"}
ACO_TABELA = {500.0: "50A", 600.0: "60A"}


@dataclass(frozen=True)
class ParametrosArmacao:
    """Escolhas do detalhamento (vão para a Central de critérios no V.9). Bitolas e agregado em mm."""
    phi_porta: float = 10.0           # porta-estribos (padrão do VigaCalc)
    phi_comp: float = 12.5            # As′
    phi_pele: float = 8.0
    brita: float = 19.0
    # D-540 (pedido do Eng. Rodrigo, 23/11/2026; decisão dele no mesmo dia: 5 cm só na face de cima, por onde a agulha
    # entra; diâmetro da agulha 45 mm, configurável nos critérios «vigas_diametro_vibrador»): abertura livre (cm) para a
    # agulha em cada camada da face de cima; 0 = sem abertura
    vibrador: float = 4.5
    vibrador_todas_as_faces: bool = False          # True: a abertura também na face de baixo

    def vibrador_na(self, face: str) -> float:
        """Abertura do vibrador (cm) no arranjo da face (D-540)."""
        return self.vibrador if face == SUPERIOR or self.vibrador_todas_as_faces else 0.0
    aco_estribo: str | None = None    # «50A» ou «60A» na tabela; None: 60A se a bitola não é de CA-50
    suspensao_dobrada: bool = True    # V.6c3a: suspensão em barras dobradas onde couberem (preferência, D-293)
    alpha_dobra: float = 45.0         # graus, inclinação das barras dobradas de suspensão (D-294)
    # suspensão em grampos em U verticais na viga que recebe, como no TQS e nos exemplos do escritório (decisão do Eng.
    # Rodrigo, 18/11/2026, D-405): tem precedência sobre as dobradas; φ dos grampos (exemplos: φ 10)
    suspensao_grampo: bool = True
    phi_grampo: float = 10.0
    # CAL.11 (D-2002, 11/12/2026): grampos de suspensão da bitola que dá o menor peso entre `bitolas_grampo`, de φ do
    # estribo até `phi_grampo` (n = ⌈As,susp/(2·A1)⌉ com cada uma): carga pequena com 1 grampo ø5 no lugar de 1 ø10
    # (a mesma As,susp da 18.3.6, menos aço sobrando). Critério `vigas_suspensao_grampo_mais_leve`; aqui desligado,
    # para os cálculos avulsos e os oráculos à mão (φ `phi_grampo` sempre)
    grampo_mais_leve: bool = False
    bitolas_grampo: tuple = (5.0, 6.3, 8.0, 10.0)
    # D-407: estribos abertos (U) onde podem ser (18.3.3.2: o ramo horizontal envolve a face tracionada; 18.3.4: com
    # torção, sempre fechados); desligado por padrão
    estribo_aberto: bool = False
    phi_torcao: float = 10.0          # D-408: barras longitudinais de torção de cima e de baixo
    tsd_ruido: float = 0.1            # kN·m: abaixo disso a torção da grelha é ruído numérico, sem barras (D-408)
    # D-409: grampos horizontais de ancoragem dos positivos no apoio extremo quando o gancho não cabe (K4 = 1 do TQS)
    grampo_ancoragem: bool = True
    # K144 do TQS (docs.tqs.com.br id 2037714091, indicado pelo Eng. Rodrigo em 18/11/2026; D-414): grampos no negativo
    # do apoio extremo quando o gancho não ancora, só em pilar que continua em cima com a mesma seção (fora de balanço,
    # de apoio de alavanca e da redução por compressão no pilar, K135)
    grampo_negativo: bool = True
    phi_grampo_ancoragem: float = 10.0
    # CAL.15 (D-2113, 12/12/2026): bitola dos grampos de ancoragem pela quantidade, como o TQS (docs.tqs.com.br id
    # 1903876504, critério K4, caso 3: a 2ª bitola da tabela de flexão com 1 ou 2 grampos, a 3ª com até 4 e a 4ª nos
    # demais; tabela do TQS 5 / 6,3 / 8 / 10). Conferido nos FLEXPS.LST da OBRA-2 e da OBRA-3 R02: NB 1 → ø6,3, NB 3 → ø8,
    # NB 4, 5, 10, 16 → ø10. A 4ª bitola é `phi_grampo_ancoragem`. Critério `vigas_ancoragem_grampo_pela_quantidade`;
    # aqui desligado (ø10 sempre, D-2003), para os cálculos avulsos e os oráculos à mão
    grampo_ancoragem_pela_quantidade: bool = False
    bitolas_grampo_ancoragem: tuple = ((6.3, 2), (8.0, 4))     # (φ mm, máximo de grampos) antes da `phi_grampo_ancoragem`
    # CAL.12 (D-2003, 11/12/2026): no apoio extremo o trecho RETO das barras de baixo dentro do apoio (t − c) tem de
    # alcançar o ℓb,nec com gancho (18.3.2.4.1, ancoragem «a partir da face do apoio»; 9.4.2.5, α = 0,7: o gancho reduz
    # o ℓb,nec, não o completa). Onde t − c < ℓb,nec, a parte (ℓb,nec − t + c)/ℓb,nec da força Rst vai a grampos
    # horizontais (D-409) e as barras ficam com o gancho mínimo; é o caso 3 do critério K4 = 1 do TQS (docs.tqs.com.br
    # id 3572 e 1338999943: barras com gancho de 13φ «complementadas por grampos» quando R ≤ be < ℓb,nec com gancho).
    # Até a CAL.11 a perna vertical do gancho completava o ℓb,nec (VigaCalc). Critério `vigas_ancoragem_reta_no_apoio`;
    # aqui desligado, para os cálculos avulsos e os oráculos à mão
    ancoragem_reta_no_apoio: bool = False
    # CAL.13 (D-2110, 12/12/2026): a força a ancorar no apoio extremo Rst = (aℓ/d)·Vd (18.3.2.4.1) com o Vd DAQUELE apoio
    # (a maior |V| da envoltória entre a ponta da viga e a face interna do apoio), como o TQS (Asapo[+] do RELGER.LST =
    # Vd do apoio/fyd), no lugar da maior cortante do vão inteiro (a da outra ponta, a favor da segurança). Critério
    # `vigas_ancoragem_cortante_do_apoio`; aqui desligado, para os cálculos avulsos e os oráculos à mão
    ancoragem_cortante_do_apoio: bool = False
    # CAL.13 (D-2111, 12/12/2026): o trecho reto da D-2003 comparado com 0,7·máx(ℓb·As,calc/As,ef; ℓb,mín), como o TQS
    # (K4 = 1: lbeg = 0,7·lbe, com os mínimos em lbe), no lugar do ℓb,nec da 9.4.2.5 (α = 0,7 só na primeira parcela,
    # ℓb,mín inteiro). NÃO é a norma: com o ℓb,mín governando, o grampo da D-2003 sai por meio centímetro. Critério
    # `vigas_ancoragem_minimo_como_tqs`; desligado por padrão (hipótese conservadora)
    ancoragem_minimo_como_tqs: bool = False
    # CAL.14 (D-2112, 12/12/2026): força a ancorar no apoio extremo com o MOMENTO POSITIVO do apoio, Fsd = MSd/z +
    # (aℓ/d)·VSd (NBR 6118:2023 com a Emenda 1:2026, 18.3.2.4 b; MSd só se positivo, na extremidade do vão efetivo).
    # V116 da OBRA-2: viga 30/50 apoiada nas vigas protendidas, Md = +282 kN·m no apoio V801; o TQS ancora a armadura de
    # tração da seção do apoio (Asn, K4 = 1) com 10 grampos ø10 e o Estructo só (aℓ/d)·Vd, nenhum. Critério
    # `vigas_ancoragem_momento_apoio`; aqui desligado, para os cálculos avulsos e os oráculos à mão
    ancoragem_momento_apoio: bool = False
    # estribos de 4 ou 6 ramos: uma barra em cada vértice (construtivo; pedido do Eng. Rodrigo, 18/11/2026, D-412):
    # n ≥ ramos nas faces de cima e de baixo, trocando a bitola por outra menor de área equivalente quando o consumo
    # fica menor (ex.: 5 ø 12.5 no lugar de 3 ø 16); bitola mínima dessa troca
    barra_nos_vertices: bool = True
    # furos (V.6c4b2, exemplo V5 do escritório, 18/11/2026: «2 N7 ø 8», banzos «3 N9 ø 5», suspensão do φ dos estribos)
    phi_furo: float = 8.0             # barras horizontais acima e abaixo do furo
    phi_banzo_furo: float = 5.0       # estribos dos banzos
    # barras numa camada do banzo do furo: passando disso, a bitola sobe até caber (Eng. Rodrigo, 27/11/2026, D-554
    # item 20: 5 ø8 em bw = 20 não deixavam vão para o vibrador; «aumente a bitola nesse caso»)
    max_barras_banzo_furo: int = 4
    s_banzo_furo: float = 15.0        # cm, espaçamento máximo dos estribos dos banzos (HIPÓTESE, D-416)
    banzo_furo_min: float = 15.0      # cm: furo mais estreito que isso não leva estribos nos banzos (V5: F11, D-416)
    # D-416 (exemplo V5 do escritório, 18/11/2026: o F11 de ø10 dispensa a verificação da 13.2.5.1 e mesmo assim tem o
    # Det. F11): o furo que dispensa leva o reforço construtivo (2 barras em cima e 2 embaixo, 1 estribo de suspensão
    # de cada lado); False = só o contorno do furo
    reforcar_furo_dispensado: bool = True
    # FR.6b (procedimento França 9452, D-1241; critérios `vigas_furo_*`): estribos dos banzos pela largura do furo
    # (mínimo pela tabela a + 2c, cm → n, e o Asw calculado, dispensado abaixo de `dispensa_asw_banzo_furo` cm²) no
    # lugar do espaçamento máximo da D-416; suspensão com 4 ramos em bw acima de `suspensao_quatro_ramos_bw` cm (0
    # desliga); barras do furo com no mínimo 50φ (múltiplo de 5 cm, ≥ 40 cm) além das bordas
    estribos_banzo_pela_largura: bool = False
    estribos_banzo_largura: tuple = ((26.0, 1), (40.0, 2), (60.0, 3), (80.0, 4), (100.0, 5))
    dispensa_asw_banzo_furo: float = 0.4
    suspensao_quatro_ramos_bw: float = 35.0
    ancoragem_furo_50phi: bool = False
    # FR.6a: altura interna mínima (cm) do estribo do banzo do furo (0 desliga); a mesma do dimensionamento
    estribo_banzo_furo_min: float = 8.0
    # estribo fechado (lado de cima sobreposto) nos vãos com torção (exemplo do escritório, 18/11/2026)
    estribo_fechado_torcao: bool = True
    # D-413: estribo de 2 ramos feito de 2 peças em C (exemplo do escritório, 18/11/2026); desligado por padrão e
    # nunca com torção (17.5.1.6 pede estribo fechado), nem aberto, nem com 4 ou 6 ramos (hipótese conservadora)
    estribo_em_c: bool = False
    # escolha do editor de armaduras (D-413, `Viga.tipo_estribo`): «Automático», «Normal», «Fechado», «Aberto», «Em C»
    tipo_estribo: str = "Automático"
    phi_min_vertices: float = 10.0
    # bitolas para trocar a φ por menores de área equivalente (D-412): as da NBR 7480 do VigaCalc restritas às
    # disponíveis do escritório (`processamento.parametros_armacao`, otimização item 6)
    bitolas: tuple[float, ...] = pm.BITOLAS_MM
    # «Impor bitola» (TQS V26, 28/11/2026): ((rótulo da seção, φ mm), ...) — a φ das barras de flexão daquela seção
    # («Vão k» o positivo, «Apoio X» o negativo) no lugar da `phi_long`; n pela As e pelo MRd do arranjo real, como sempre
    bitolas_impostas: tuple[tuple[str, float], ...] = ()
    # escolha da bitola de flexão por seção (D-1030, comparação de aço com o TQS, 29/11/2026): vazio = todas as barras de
    # flexão com a φ `phi_long` (16 mm, o comportamento até aqui); com bitolas, cada vão e cada apoio escolhe entre elas a
    # bitola × número de barras de menor área que resiste (As e MRd do arranjo real, mínimo de 2 barras), empate com a
    # maior φ, uma bitola por seção, como o TQS (docs.tqs.com.br id 3761, «Flexão» das vigas; RELGER.LST do edifício de
    # teste: ø10 a ø16 escolhidas pela As do trecho); `max_barras_flexao` (0 = sem limite): passando dele, a bitola sobe
    # (HIPÓTESE da D-1030: no TQS, no máximo 4 barras por face nas vigas de 15 cm); `folga_bitola_flexao`: entre as de área
    # até essa fração acima da menor, a de menos barras (HIPÓTESE da D-1030, RELGER: 2 ø12,5 no lugar de 3 ø10)
    bitolas_flexao: tuple[float, ...] = ()
    max_barras_flexao: int = 0
    folga_bitola_flexao: float = 0.10
    # D-1732 (calibração do detalhamento, 10/12/2026): os porta-estribos entram no MRd da face onde já estão ancorados
    # (a ℓb das duas pontas, 9.4.2.4), como as barras de flexão; antes só ocupavam lugar no arranjo e o reforço repetia
    # as mesmas barras ao lado deles (V101 da OBRA-2: 2 ø10 porta + 2 ø10 de reforço; o TQS, 2 ø10). Critério
    # `vigas_porta_estribos_na_capacidade`; aqui desligado, para os cálculos avulsos e os oráculos à mão
    porta_na_capacidade: bool = False
    # CAL.2 (D-1735, calibração do detalhamento contra o TQS, 11/12/2026): o negativo longo de bitola grossa vai só até
    # onde |Md| decalado cabe no mesmo número de barras de uma bitola menor das `bitolas_flexao`; as pontas seguem com
    # essa bitola, emendadas (`_escalonar_negativos`). Critério `vigas_negativo_escalonado`; aqui desligado, para os
    # cálculos avulsos e os oráculos à mão
    negativo_escalonado: bool = False
    # CAL.3 (D-1736, calibração do detalhamento contra o TQS, 11/12/2026): o reforço que iria da ponta da viga até um
    # trecho descoberto sobre um porta-estribo de área suficiente vira o gancho do próprio porta-estribo (calculado no
    # apoio extremo, a perna mínima na ponta livre), que passa a contar inteiro ali (V101 N5 da OBRA-2, 2 ø10 C=61 ao
    # lado do porta-estribo 2 ø10; o TQS só dobra a barra corrida). Critério `vigas_porta_estribos_como_reforco`; só com o
    # `porta_na_capacidade`. Aqui desligado, para os cálculos avulsos e os oráculos à mão
    porta_como_reforco: bool = False
    # CAL.3 (D-1737): porta-estribo sobreposto a um negativo longo (em cima) ou a um positivo que vai aos apoios
    # (embaixo) de mesma quantidade e bitola vira uma barra só com ele, sem o traspasse (o pedido de juntar barras iguais
    # da D-1735 estendido aos porta-estribos; V101 N1 do TQS, 2 ø10 corridas). Critério `vigas_juntar_porta_estribos`;
    # aqui desligado
    juntar_porta_estribos: bool = False
    # CAL.4 (D-1739, calibração do detalhamento contra o TQS, 11/12/2026): o positivo «cortado» cujo trecho (aℓ + ℓb além
    # do ponto em que passa a ser necessário) já chega às duas pontas do positivo que vai aos apoios deixa de ser
    # cortado: todas as barras vão aos apoios numa posição só, ancoradas com a As,ef de todas (V107 da OBRA-2: 2 ø25
    # com gancho + 2 ø25 retas do mesmo tamanho; o TQS leva as 5 ø20 aos apoios). Critério
    # `vigas_juntar_positivo_cortado`; aqui desligado, para os cálculos avulsos e os oráculos à mão
    juntar_positivo_cortado: bool = False
    # CAL.6 (D-1826, calibração do detalhamento contra o TQS, 11/12/2026): o porta-estribo nunca é mais fino que o
    # estribo mais grosso da viga (o canto do estribo dobra em volta dele; HIPÓTESE construtiva). Critério ligado no
    # processamento; aqui desligado, para os cálculos avulsos e os oráculos à mão
    porta_ao_menos_estribo: bool = False
    # CAL.6 (D-1827): com bitolas finas (abaixo de `PHI_FINA`) nas `bitolas_flexao` ou no porta-estribo, a viga também é
    # armada sem elas (bitolas de flexão a partir de ø10 e porta-estribo ø10, o detalhamento até a CAL.5) e fica a de
    # menor peso; no empate, a de menos posições. A escolha por seção (D-1030) olha só a seção: uma ø8 num apoio ao lado
    # de uma ø10 no outro impede juntar as barras de cima numa só (V14, V117 da OBRA-3) e pode custar mais que a
    # economia da bitola. Critério `vigas_bitolas_finas_so_se_economizam`; aqui desligado
    comparar_sem_finas: bool = False
    # CAL.6 (D-1825): as bitolas finas (abaixo de `PHI_FINA`) só em grupos de até `max_barras_finas` barras numa seção,
    # reforço ou ponta escalonada; acima disso, a bitola de ø10 para cima (RELGER.LST das OBRA-2 e OBRA-3: o TQS só
    # usa 2 ø8 e 2 ø6,3, nunca 3 ou 4; 4 ø8 em duas camadas numa viga de 14 cm, no lugar de 2 ø12,5, não é o detalhe
    # do escritório). Critério `vigas_bitolas_finas_max_barras`; aqui 0, sem limite
    max_barras_finas: int = 0
    # CAL.7 (D-1828, calibração do detalhamento contra o TQS, 11/12/2026): os positivos que vão aos apoios em vãos
    # vizinhos, de mesma quantidade e bitola, com o fundo e a largura iguais dos dois lados do apoio interno, viram uma
    # barra só que atravessa o apoio, enquanto a barra couber em 12 m (V12 da OBRA-3 R02: o TQS corre 2 ø8 C=1180 por
    # P19 e P20; o Estructo parava cada vão 10φ além da face, 18.3.2.4 c, e punha reforços curtos nos apoios). Critério
    # `vigas_juntar_positivos_apoios`; aqui desligado, para os cálculos avulsos e os oráculos à mão
    juntar_positivos_apoios: bool = False
    # CAL.8 (D-1829, 11/12/2026): onde a cadeia de positivos iguais parte por passar de 12 m, as duas barras se emendam
    # por traspasse sobre o apoio (18.3.2.4, último parágrafo; o TQS sobrepõe as duas, V29 da OBRA-3 R02 no P9), no lugar
    # de parar 10φ além de cada face com um reforço curto no meio. Critério `vigas_emendar_positivos_apoio`; aqui
    # desligado, para os cálculos avulsos e os oráculos à mão
    emendar_positivos_apoio: bool = False
    # CAL.9 (D-2000, 11/12/2026): vãos vizinhos com positivos que vão aos apoios da mesma bitola e quantidades
    # diferentes correm a menor quantidade numa barra só pelo apoio interno; as que sobram ficam como estavam (V118 da
    # OBRA-3 R02, 4/2 ø10; o TQS corre 2 ø10). Só com `juntar_positivos_apoios`. Critério `vigas_juntar_parte_positivos`;
    # aqui desligado, para os cálculos avulsos e os oráculos à mão
    juntar_parte_positivos: bool = False
    # CAL.10 (D-2001, 11/12/2026): ponta das barras de baixo nos apoios internos onde nenhuma barra atravessa o apoio
    # (bitola, fundo ou largura diferentes dos dois lados; raiz do balanço). `POSITIVO_10PHI`: 10φ além da face
    # (18.3.2.4.1, último parágrafo, quando não há possibilidade de momento positivo no apoio); `POSITIVO_EMENDA`: sobre
    # pilar (vento e recalque) ou com Md > 0 da decalada no apoio, as barras dos dois lados se emendam sobre ele pelo
    # traspasse ℓ0t da norma (o mesmo da D-1829); `POSITIVO_30PHI`: 30φ além da face em todo apoio interno (o que o TQS
    # faz nas OBRA-2 e OBRA-3; V118 da OBRA-3 R02 no P21, 34,5 cm de sobreposição). Critério
    # `vigas_positivo_apoio_interno`; aqui 10φ, para os cálculos avulsos e os oráculos à mão
    positivo_apoio_interno: str = "10φ além da face (18.3.2.4.1)"

    # CAL.17 (D-2704, 24/12/2026): com momento positivo no apoio interno, as barras de baixo que chegam a ele passam para o
    # outro vão (uma barra só com a do vizinho de mesma bitola, ou a emenda da força que falta), também os positivos
    # cortados, como o TQS (`_positivos_sobre_o_apoio`). Critério `vigas_positivo_continuo_no_apoio`; aqui desligado, para
    # os cálculos avulsos e os oráculos à mão
    positivo_continuo_no_apoio: bool = False

    # VI.11d2s7 (D-2621, 23/12/2026): as barras de baixo que chegam a um apoio cujo negativo pede armadura dupla cobrem a
    # As′ dele (17.2.2 e 14.6.4.3), ancoradas por ℓb,nec além da face (9.4.2.5), como o TQS, que arma o vão com a maior
    # entre a As do M+ e a As′ das pontas (D-2443). Critério `vigas_comprimida_do_apoio_embaixo`; aqui desligado (só o
    # aviso), para os cálculos avulsos e os oráculos à mão
    comprimida_do_apoio: bool = False

    def fina_demais(self, phi: float, n: int) -> bool:
        """D-1825: n barras de φ fina passam do limite `max_barras_finas`."""
        return bool(self.max_barras_finas) and phi < PHI_FINA - 1e-9 and n > self.max_barras_finas


# bitola (mm) a partir da qual as barras longitudinais eram escolhidas até a CAL.5 (D-1030, porta-estribos do VigaCalc)
PHI_FINA = 10.0


# ---------------------------------------------------------------- ancoragem (armacao.py do VigaCalc)


def boa_aderencia(y_cm: float, h_cm: float) -> bool:
    """9.3.1: com h < 60 cm, até 30 cm acima da face inferior; com h ≥ 60 cm, a mais de 30 cm abaixo da face
    superior (y medido da face inferior)."""
    return y_cm <= 30.0 if h_cm < 60.0 else h_cm - y_cm >= 30.0


def pino(phi: float, fyk: float = 500.0) -> float:
    """Pino do gancho em múltiplos de φ (Tabela 9.1): CA-50 5φ (φ < 20) ou 8φ; CA-60 6φ (8φ acima de 20 mm)."""
    if phi >= 20.0:
        return 8.0
    return 6.0 if fyk >= 600.0 else 5.0


def perna_minima(phi: float, fyk: float = 500.0) -> int:
    """Gancho a 90°: 8φ + D/2 + φ, medida externa (9.4.2.3), em cm inteiros para cima."""
    return math.ceil((8.0 + pino(phi, fyk) / 2.0 + 1.0) * phi / 10.0 - 1e-6)


def bitola_grampo_ancoragem(as_rst: float, par: ParametrosArmacao) -> tuple[float, int]:
    """(φ mm, n) dos grampos horizontais de ancoragem para a área `as_rst` (cm²), cada grampo com 2 pernas:
    n = ⌈As,rst/(2·A1)⌉, no mínimo 1 (D-409). Com `grampo_ancoragem_pela_quantidade` (D-2113, como o TQS, critério K4
    caso 3, docs.tqs.com.br id 1903876504) fica a primeira bitola de `bitolas_grampo_ancoragem` cujo n não passa do
    máximo dela (ø6,3 até 2 grampos, ø8 até 4); senão `phi_grampo_ancoragem` (ø10)."""
    def n_de(phi_: float) -> int:
        return max(1, math.ceil(as_rst / (2.0 * pm.area_barra(phi_)) - 1e-9))
    if par.grampo_ancoragem_pela_quantidade:
        for phi_, n_max in par.bitolas_grampo_ancoragem:
            if phi_ < par.phi_grampo_ancoragem and n_de(phi_) <= n_max:
                return phi_, n_de(phi_)
    return par.phi_grampo_ancoragem, n_de(par.phi_grampo_ancoragem)


def _grampo_ancoragem(apoio: ApoioViga, direita: bool, as_rst: float, ini: float, fim: float, bw: float, h: float,
                      c: float, phit: float, pv, par: ParametrosArmacao, comprimentos: list,
                      face: str = "inferior", motivo: str = "", fck: float = 0.0) -> GrampoAncoragem:
    """Grampo horizontal de ancoragem (D-409, hipóteses conservadoras): as duas pernas levam a força a ancorar
    Rst = (aℓ/d)·Vd (18.3.2.4.1), n = ⌈As,rst/(2·A1)⌉ (no mínimo 1); a curva fica no cobrimento da face de fora do
    apoio e cada perna atravessa o apoio (t − c) e entra no vão o ℓb básico do grampo (9.4.2.4) além da face; largura
    entre as pernas = bw − 2c − 2φt (por dentro dos estribos). Medidas em cm, inteiros para cima (a largura para baixo)."""
    phi, n = bitola_grampo_ancoragem(as_rst, par)
    a1 = pm.area_barra(phi)
    lbg = lb_cm(fck or pv.fck, phi, pv.fyk, face != SUPERIOR, pv.crit)   # 9.3.1: em cima, má aderência (conservador)
    perna = math.ceil(apoio.largura * CM - c + lbg - 1e-6)
    largura = math.floor(bw - 2 * c - 2 * phit / 10.0 + 1e-6)
    if direita:
        s1 = fim
        s0 = s1 - perna / CM
        sentido = -1
    else:
        s0 = ini
        s1 = s0 + perna / CM
        sentido = 1
    comprimentos.append((f"{n} Ø{_b(phi)} grampo de ancoragem {'do negativo ' if face == SUPERIOR else ''}em "
                         f"{apoio.nome}", f"s = {_n(s0, 3)} a {_n(s1, 3)} m",
                         f"{motivo or 'o gancho não cabe no apoio (r + 5,5φ, 18.3.2.4.1)'}: n = ⌈{_n(as_rst, 2)}/"
                         f"(2·{_n(a1, 3)})⌉ = {n}; perna = t − c + ℓb = {_n(apoio.largura * CM - c, 1)} + "
                         f"{_n(lbg, 1)} cm ({'D-414' if face == SUPERIOR else 'D-409'})"
                         + ("; bitola pela quantidade, como o TQS (D-2113)" if par.grampo_ancoragem_pela_quantidade
                            else "")))
    return GrampoAncoragem(apoio.nome, n, phi, s0, s1, sentido, perna, largura, face)


COMPRIMENTO_MAXIMO_CM = 1200     # pedido do Eng. Rodrigo (23/11/2026): barra comercial de 12 m, nunca mais longa
ALFA_0T_TODAS = 2.0              # Tabela 9.4 (9.5.2.2.1): mais de 50 % das barras emendadas na mesma seção
# CAL.10 (D-2001): opções do critério `vigas_positivo_apoio_interno`
POSITIVO_10PHI = "10φ além da face (18.3.2.4.1)"
POSITIVO_EMENDA = "Emenda sobre pilares e onde há Md positivo (18.3.2.4.1)"
POSITIVO_30PHI = "30φ além da face (como o TQS)"


def _para_cima_5(v_cm: float) -> int:
    return int(math.ceil(v_cm / 5.0 - 1e-9) * 5)


def emendar(b: BarraViga, l0: float, pontos: list[float]) -> list[BarraViga]:
    """A barra `b` em peças de no máximo COMPRIMENTO_MAXIMO_CM (medidas externas, ganchos inclusive), emendadas com o
    traspasse `l0` (m) centrado em cada emenda. Cada emenda fica no ponto de `pontos` mais adiante que ainda deixa a
    peça dentro do máximo; sem ponto que sirva, no ponto que deixa a peça com o máximo (arredondado a 5 cm para trás).
    A primeira peça leva o gancho da esquerda; a última, o da direita."""
    pecas, sa, ge = [], b.s0, b.gancho_e
    while math.ceil((b.s1 - sa) * CM + ge + b.gancho_d - 1e-6) > COMPRIMENTO_MAXIMO_CM:
        fim_max = sa + (COMPRIMENTO_MAXIMO_CM - ge) / CM            # ponta direita mais longe da peça (sem gancho)
        cabe = [p for p in pontos if sa + l0 / 2 + 0.01 < p <= fim_max - l0 / 2 + 1e-9 and p + l0 / 2 < b.s1]
        if cabe:
            e = max(cabe)
        else:
            # de 5 em 5 cm para trás, sem a peça passar da ponta da própria barra (só a perna não coube, D-2705)
            e = math.floor((min(fim_max, b.s1) - l0 / 2) * 20 + 1e-9) / 20
            if e - l0 / 2 <= sa + 1e-6:
                raise ValueError("traspasse maior que a barra comercial")
        pecas.append(dataclasses.replace(b, s0=round(sa, 4), s1=round(e + l0 / 2, 4), gancho_e=ge, gancho_d=0.0))
        sa, ge = e - l0 / 2, 0.0
    pecas.append(dataclasses.replace(b, s0=round(sa, 4), gancho_e=ge))
    return pecas


def area_de_baixo_no_ponto(barras: list[BarraViga], x: float, lb) -> float:
    """D-2621: área (cm²) das barras de baixo que trabalham na abscissa x, cada uma pela fração da ancoragem reta que
    tem até a ponta mais próxima (9.4.2.5: ℓ/ℓb, no máximo 1; gancho não conta na barra comprimida, 9.4.2.1). `lb(φ)`:
    ℓb (m) embaixo."""
    return sum(b.qtd * pm.area_barra(b.phi) * min(1.0, max(0.0, min(x - b.s0, b.s1 - x)) / lb(b.phi))
               for b in barras if b.face == INFERIOR)


def _ate_onde_segue(b: BarraViga, ent, ini: float, fim: float, direita: bool) -> float:
    """V.8f: a abscissa até onde a ponta da barra de baixo pode ir: a ponta da viga, o cobrimento do primeiro trecho em que o
    fundo fica acima dela (fora dos apoios, onde o pilar completa o concreto) ou os 12 m da barra comercial."""
    folga = (COMPRIMENTO_MAXIMO_CM - b.comprimento) / CM
    limite = min(fim, b.s1 + folga) if direita else max(ini, b.s0 - folga)
    if not (ent.secoes or ent.desniveis):
        return limite
    c, nivel = ini - ent.s_inicio, _nivel_da_barra(b, ent) + 1e-6
    quebras = sorted({s for s, *_r in ent.secoes} | {s for s, _d in ent.desniveis} | {s for ap in ent.apoios for s in (ap.s0, ap.s1)}
                     | {ent.s_inicio, ent.s_fim})
    trechos = list(zip(quebras, quebras[1:]))
    for a, z in trechos if direita else reversed(trechos):
        if (z <= b.s1 + 1e-9 if direita else a >= b.s0 - 1e-9) or z - a < 1e-3:
            continue
        meio = 0.5 * (a + z)
        if not any(ap.s0 <= meio <= ap.s1 for ap in ent.apoios) and _fundo_da_viga(ent, meio) > nivel:
            return min(limite, a - c) if direita else max(limite, z + c)
    return limite


def cobrir_comprimida(barras: list[BarraViga], ent, ini: float, fim: float, faces, comp: float, lb) -> list[tuple[BarraViga, BarraViga]]:
    """V.8f (D-4554): nas faces `faces` do apoio, estica de 1 em 1 cm as pontas retas das barras de baixo que entram no apoio até a área
    ancorada (`area_de_baixo_no_ponto`) chegar à As′ `comp` (cm²). Com degrau no fundo, a barra da viga mais alta para no apoio
    (D-2705) e o gancho dela não conta na compressão (9.4.2.1): quem completa é a da viga mais rasa, que entra reta no concreto
    da mais alta. Muda `barras` no lugar e devolve [(antes, depois)]; se nem assim chega, deixa as barras como estavam."""
    antes = list(barras)
    for x in faces:
        for _ in range(400):
            if area_de_baixo_no_ponto(barras, x, lb) >= comp:
                break
            andou = False
            for k, b in enumerate(barras):
                # no apoio largo a ponta pode ter ficado dentro dele, antes da face x
                if b.face != INFERIOR or b.papel not in (PRINCIPAL, PORTA) or b.s0 >= max(faces) or b.s1 <= min(faces):
                    continue
                direita = b.s1 - x <= x - b.s0          # a ponta mais perto de x, ou a que não chega a x
                if min(b.s1 - x, x - b.s0) >= lb(b.phi) or (b.gancho_d if direita else b.gancho_e) > 0.0:
                    continue
                limite = _ate_onde_segue(b, ent, ini, fim, direita)
                nova = replace(b, s1=round(min(b.s1 + 0.01, limite), 4)) if direita else replace(b, s0=round(max(b.s0 - 0.01, limite), 4))
                if (nova.s1 - b.s1 if direita else b.s0 - nova.s0) > 1e-5:
                    barras[k], andou = nova, True
            if not andou:
                barras[:] = antes
                return []
    return [(a, b) for a, b in zip(antes, barras) if a is not b]


def _juntar_iguais(barras: list[BarraViga]) -> list[BarraViga]:
    """Porta-estribos e barras de torção (papel PORTA) da mesma face, bitola e trecho viram uma peça só, com as
    quantidades somadas (D-408: as de torção coincidiam com os porta-estribos e saíam em duas filas iguais)."""
    saida: list[BarraViga] = []
    for b in barras:
        igual = next((o for o in saida if b.papel == PORTA == o.papel and (o.face, o.phi, o.gancho_e, o.gancho_d)
                      == (b.face, b.phi, b.gancho_e, b.gancho_d) and abs(o.s0 - b.s0) < 1e-6
                      and abs(o.s1 - b.s1) < 1e-6), None)
        if igual is None:
            saida.append(b)
        else:
            saida[saida.index(igual)] = dataclasses.replace(igual, qtd=igual.qtd + b.qtd,
                                                            descricao=f"{igual.descricao} + {b.descricao}")
    return saida


def _pode_abrir(res: ResultadoViga, trecho, s0: float, s1: float, indice: int, avisos: list) -> bool:
    """Estribo aberto em cima (D-407) só onde a face de cima nunca é tracionada e sem torção: 18.3.3.2 pede o ramo
    horizontal envolvendo a armadura tracionada (embaixo, nos positivos) e, se a face oposta também puder ser tracionada,
    o ramo horizontal ali; 18.3.4 pede estribos fechados com torção. A favor da segurança, qualquer momento negativo no
    trecho (envoltória ELU) fecha o estribo, sem a alternativa da barra adicional."""
    if trecho.torcao is not None and trecho.tsd >= ParametrosArmacao().tsd_ruido:
        avisos.append(f"Vão {indice}: estribos fechados (torção, 18.3.4).")
        return False
    if getattr(trecho, "acao_local", None) is not None:                                   # FR.3a (D-1163)
        avisos.append(f"Vão {indice}: estribos fechados ({trecho.acao_local.tipo.lower()} na borda, D-1163).")
        return False
    if getattr(trecho, "desnivel", None) is not None:                                     # FR.4c2 (D-1167)
        avisos.append(f"Vão {indice}: estribos fechados (negativo da laje na viga de desnível, D-1167).")
        return False
    env = res.envoltoria
    m_neg = extremo(env.x, env.m_min, s0, s1, maior=False)[1]
    if m_neg < -1e-6:
        avisos.append(f"Vão {indice}: estribos fechados (momento negativo de {_n(m_neg, 1)} kN·m traciona a face de "
                      "cima, 18.3.3.2).")
        return False
    return True


def largura_estribo(b_ext: float, ramos: int, phi: float) -> float:
    """Largura externa (cm) de cada estribo fechado com `ramos` ramos (D-406, como o V131 da 028 do escritório, «(4R)» e
    «2x4 N5»): ramos//2 estribos iguais entrelaçados, com os ramos igualmente espaçados na largura; cada um vai de um
    ramo ao de ramos/2 casas adiante, então cobre (n/2)/(n − 1) da distância entre os eixos dos ramos extremos
    (4 ramos: 2/3; 6 ramos: 3/5). Em cm inteiros para cima."""
    if ramos <= 2:
        return b_ext
    t = phi / 10.0
    return math.ceil((b_ext - t) * (ramos // 2) / (ramos - 1) + t - 1e-6)


def largura_estribo_interno(b_ext: float, ramos: int, phi: float) -> float:
    """Largura externa (cm) de cada estribo interno do conjunto de 6 ramos (D-406, revisão de 18/11/2026): ramos
    igualmente espaçados na largura; o interno vai de um ramo ao de 2 casas adiante, 2/(n − 1) da distância entre os
    eixos dos ramos extremos, mais φt. Em cm inteiros PARA BAIXO (decisão do Eng. Rodrigo, 18/11/2026, D-413: o
    exemplo do escritório dá 46,9 e usa 46). Com 4 ramos (D-1768, o estribo fechado do TQS), um interno só, do ramo 2
    ao 3: 1/3 da distância."""
    t = phi / 10.0
    return math.floor((b_ext - t) * passo_interno(ramos) / (ramos - 1) + t + 1e-6)


def passo_interno(ramos: int) -> int:
    """Casas de ramo cobertas por cada estribo interno do conjunto com externo: 1 com 4 ramos (2–3, D-1768) e 2 com
    6 ramos (2–4 e 3–5, D-406). São ramos/2 − 1 internos, o primeiro no ramo 2 e cada um uma casa adiante."""
    return max(1, ramos // 2 - 1)


def gancho_estribo(phi: float) -> float:
    """Ponta de 135° do estribo: máx(5φ; 5 cm) + 2,5φ da dobra (9.4.6.1), cm por ponta."""
    return max(5.0 * phi / 10.0, 5.0) + 2.5 * phi / 10.0


@dataclass(frozen=True)
class Ancoragem:
    """Ancoragem com gancho de uma posição tracionada num apoio extremo (9.4.2 e 18.3.2.4). Medidas em cm."""
    rotulo: str
    phi: float                        # mm
    boa: bool
    fbd: float                        # MPa
    lb: float
    as_calc: float                    # cm²
    as_ef: float                      # cm²
    lb_nec: float
    disponivel: float                 # trecho reto no apoio, t − c
    perna: float
    perna_max: float                  # h − 2c
    reto_min: float                   # máx(r + 5,5φ; 6 cm)
    alpha: float = 0.7

    @property
    def ok(self) -> bool:
        return (self.disponivel + self.perna >= self.lb_nec - 1e-6 and self.disponivel >= self.reto_min - 1e-6
                and self.perna <= self.perna_max + 1e-6)


def lb_cm(fck: float, phi: float, fyk: float, boa: bool, crit: pm.Criterios) -> float:
    """ℓb (9.4.2.4) em cm."""
    return anc.lb(fck, phi, ACO_ANCORAGEM[fyk], boa, crit.gama_c, crit.gama_s) / 10.0


def cortante_no_apoio(env, apoio: ApoioViga, direita: bool, ini: float, fim: float) -> float:
    """D-2110: Vd do apoio extremo (kN) para a força a ancorar Rst = (aℓ/d)·Vd da 18.3.2.4.1: a maior |V| da envoltória
    entre a ponta da viga e a face interna do apoio (o salto do eixo e a face incluídos), como a reação de cálculo que o
    TQS usa (Asapo[+] do RELGER.LST = Vd do apoio/fyd)."""
    a, b = (apoio.s0, fim) if direita else (ini, apoio.s1)
    return max(abs(extremo(env.x, env.v_max, a, b, True)[1]), abs(extremo(env.x, env.v_min, a, b, False)[1]))


def momento_no_apoio_extremo(env, apoio: ApoioViga, direita: bool, h: float, ini: float, fim: float) -> float:
    """D-2112: MSd > 0 (kN·m) na extremidade do vão efetivo junto ao apoio extremo (18.3.2.4 b da NBR 6118:2023 com a
    Emenda 1:2026): a = mín(t/2; 0,3h) para dentro do apoio a partir da face interna (14.6.2.4), da envoltória de
    momentos máximos (a favor da segurança: a envoltória junta o MSd e o VSd das combinações). 0 se não for positivo.
    `h` em m."""
    a = min(apoio.largura / 2.0, 0.3 * h)
    p = apoio.s0 + a if direita else apoio.s1 - a
    p = min(max(p, ini, env.x[0]), fim, env.x[-1])
    return max(0.0, extremo(env.x, env.m_max, p, p, True)[1])


def ancoragem(rotulo: str, fck: float, phi: float, fyk: float, boa: bool, as_calc: float, as_ef: float,
              disponivel: float, perna_max: float, crit: pm.Criterios) -> Ancoragem:
    """Gancho (α = 0,7) num apoio extremo: a perna completa o ℓb,nec que o trecho reto no apoio não alcança."""
    aco = ACO_ANCORAGEM[fyk]
    lb = lb_cm(fck, phi, fyk, boa, crit)
    lb_nec = anc.lb_nec(fck, phi, as_calc / as_ef, 0.7, aco, boa, crit.gama_c, crit.gama_s) / 10.0
    perna = max(perna_minima(phi, fyk), math.ceil(lb_nec - disponivel - 1e-6))
    reto_min = max(pino(phi, fyk) / 2.0 * phi / 10.0 + 5.5 * phi / 10.0, 6.0)
    fbd = anc.fbd(fck, phi, aco, boa, crit.gama_c)
    return Ancoragem(rotulo, phi, boa, fbd, lb, as_calc, as_ef, lb_nec, disponivel, perna, perna_max, reto_min)


# ---------------------------------------------------------------- peças


ESCALONAR_KG_MIN = 1.0       # kg: economia mínima para escalonar um negativo longo (D-1735)
DEGRAU_MINIMO = 0.01            # m: degrau do topo a partir do qual a barra de cima é interrompida (D-798)


DEGRAU_DO_TOPO = "(degrau do topo)"           # na descrição das peças cortadas no degrau


def _reta_no_degrau(ent, pv, phi: float, s_d: float, nivel: float, sentido: int) -> int:
    """D-4556: cm de barra reta além do degrau do topo em s_d, para o lado alto (`sentido` ±1), até somar um ℓb inteiro. Cada trecho de seção
    conta com a aderência que a barra tem nele (9.3.1): a seção pode mudar na outra face do pilar, depois do degrau. `nivel`: cm, o topo baixo."""
    quebras = {s for s, *_r in ent.secoes} | {s for s, _d in ent.desniveis}
    limites = sorted((q for q in quebras if (q - s_d) * sentido > 1e-3), key=lambda q: abs(q - s_d))
    falta, total, x = 1.0, 0.0, s_d
    for q in [*limites, s_d + sentido * 1e3]:
        m = 0.5 * (x + q) if abs(q - x) < 2e-3 else x + sentido * 1e-3
        y = nivel - pv.cobrimento * CM - pv.phi_estribo / 10.0 - phi / 20.0 - _fundo_da_viga(ent, m)
        l_b = lb_cm(fck_das_barras(ent, pv, True), phi, pv.fyk, boa_aderencia(y, ent.secao(m)[1] * CM), pv.crit)
        if falta * l_b <= abs(q - x) * CM:
            return math.ceil(max(total + falta * l_b, phi, 10.0) - 1e-6)          # 9.4.2.5: no mínimo 10φ e 10 cm
        falta, total, x = falta - abs(q - x) * CM / l_b, total + abs(q - x) * CM, q
    raise AssertionError("trecho sem fim")


def degraus_do_topo(barras: list[BarraViga], ent, pv, phit: float, ini: float, fim: float, avisos: list,
                    comprimentos: list, ancoragens: list, as_calc=None) -> list[BarraViga]:
    """D-798 (fatia T.4f2): barra de cima que atravessa um degrau do topo (desnível por trecho) é interrompida nele,
    como no TQS (V209 da OBRA-5: o N1 do balanço rebaixado passa reto pelo P18 e o N2 do vão começa no degrau
    com a perna para baixo). Medidas: s em m, pernas em cm.

    - As,calc/As,ef (9.4.2.5) da perna do lado alto: `as_calc(s)` dá a As exigida (cm²) na seção do apoio onde está
      o degrau; As,ef = a das barras de cima (principais e de canto) que passam o degrau. Sem apoio ou sem cálculo, 1 (Eng. Rodrigo,
      29/11/2026: detalhe enxuto, sem aço além do necessário).
    - Lado baixo (o topo rebaixado): a barra segue reta para dentro do trecho alto, ℓb,nec além da face do degrau
      (9.4.2.5, α = 1, mínimo máx(0,3ℓb; 10φ; 10 cm)), com a aderência da posição dela em cada trecho (9.3.1: a barra
      fica Δ abaixo do topo do trecho alto; `_reta_no_degrau`, D-4556); se a barra já passava disso, para ali (o trecho alto tem a barra dele). SEM a
      redução As,calc/As,ef (HIPÓTESE CONSERVADORA, D-798, 29/11/2026): no degrau a barra baixa trabalha com a tensão
      toda, com o braço do trecho baixo, e a barra do trecho alto só fica efetiva depois da ancoragem dela; sem aℓ,
      como no traspasse (a barra não para pelo diagrama, passa a força à do trecho alto). EST-ENC-DEGRAU no TQS V26:
      a barra baixa vai reta pelo pilar, 87,5 cm além do degrau na V1 (Ø16) e 75,5 cm na V2 (Ø20).
    - Lado alto: a barra começa no cobrimento da face do degrau com uma perna para baixo que faz toda a ancoragem:
      ℓb,nec com gancho (α = 0,7; As,calc = As,ef; 9.4.2.5) e no mínimo a perna a 90° (9.4.2.3), limitada a
      h − 2c − 2φt do trecho alto; porta-estribos com a perna mínima (construtivo).
    - HIPÓTESE CONSERVADORA (D-798): sem trecho reto além do degrau (o pilar não entra na ancoragem da perna) e a barra
      do lado alto sai mesmo quando só passava do degrau por uma ancoragem; degrau menor que 1 cm não interrompe.
    Barra de baixo: `interromper_no_degrau_do_fundo` (D-2705). A pele não muda (o fundo de cada trecho é o da seção dele, D-411)."""
    degraus = [g for g in getattr(ent, "degraus", []) if abs(g[2] - g[1]) >= DEGRAU_MINIMO - 1e-9]
    if not degraus:
        return barras
    c = pv.cobrimento * CM
    crit = pv.crit
    for s_d, d_esq, d_dir in degraus:
        baixo_esq = d_esq > d_dir                     # o topo rebaixado fica à esquerda (V209: o balanço)
        delta = abs(d_esq - d_dir) * CM               # cm
        h_alto = ent.secao(s_d + 1e-4 if baixo_esq else s_d - 1e-4)[1] * CM
        perna_max = math.floor(h_alto - 2 * c - 2 * phit / 10.0 + 1e-6)
        passam = [b for b in barras if b.face == SUPERIOR and b.s0 < s_d - 1e-6 and b.s1 > s_d + 1e-6]
        as_ef = sum(b.qtd * pm.area_barra(b.phi) for b in passam if b.papel in (PRINCIPAL, CANTO))
        exigida = as_calc(s_d) if as_calc is not None else None
        razao = 1.0 if exigida is None or as_ef <= 0.0 else min(1.0, max(0.0, exigida / as_ef))
        novas: list[BarraViga] = []
        for b in barras:
            if b.face != SUPERIOR or not (b.s0 < s_d - 1e-6 and b.s1 > s_d + 1e-6):
                novas.append(b)
                continue
            l_b = _reta_no_degrau(ent, pv, b.phi, s_d, -max(d_esq, d_dir) * CM, 1 if baixo_esq else -1)
            if b.papel == PORTA:
                perna = perna_minima(b.phi, pv.fyk)
            else:
                an = ancoragem(f"{b.qtd} Ø{_b(b.phi)} superior no degrau do topo em s = {_n(s_d, 2)} m", fck_das_barras(ent, pv, True),
                               b.phi, pv.fyk, boa_aderencia(h_alto - c - b.phi / 20.0, h_alto), razao, 1.0, 0.0,
                               perna_max, crit)
                perna = an.perna
                if perna > perna_max:
                    if not any(a_.startswith(an.rotulo) for a_ in avisos):
                        avisos.append(f"{an.rotulo}: a perna de ℓb,nec = {_n(an.lb_nec, 1)} cm não cabe no trecho "
                                      f"alto (h − 2c − 2φt = {perna_max} cm); ficou {perna_max} cm. Conferir a "
                                      "ancoragem.")
                    perna = perna_max
            sufixo = f" {DEGRAU_DO_TOPO}"
            if baixo_esq:
                fim_baixo = min(fim, s_d + l_b / CM)
                baixa = dataclasses.replace(b, s1=fim_baixo, gancho_d=0.0, ponta_d=0.0, descricao=b.descricao + sufixo)
                alta = dataclasses.replace(b, s0=s_d + c / CM, gancho_e=float(perna), ponta_e=0.0,
                                           descricao=b.descricao + sufixo)
            else:
                ini_baixo = max(ini, s_d - l_b / CM)
                baixa = dataclasses.replace(b, s0=ini_baixo, gancho_e=0.0, ponta_e=0.0, descricao=b.descricao + sufixo)
                alta = dataclasses.replace(b, s1=s_d - c / CM, gancho_d=float(perna), ponta_d=0.0,
                                           descricao=b.descricao + sufixo)
            novas.append(baixa)
            if alta.s1 - alta.s0 > 0.01:
                novas.append(alta)
            comprimentos.append((f"{b.qtd} Ø{_b(b.phi)} superior no degrau de {_n(delta, 0)} cm em s = {_n(s_d, 3)} m",
                                 f"lado baixo até s = {_n(baixa.s1 if baixo_esq else baixa.s0, 3)} m; lado alto de "
                                 f"{_n(alta.s0, 3)} a {_n(alta.s1, 3)} m",
                                 f"reta ℓb,nec = {l_b} cm além do degrau (As,calc/As,ef = 1, 9.4.2.5); "
                                 f"perna {perna:g} cm no lado alto "
                                 f"({'perna mínima, 9.4.2.3' if b.papel == PORTA else 'ℓb,nec com gancho, 9.4.2.5'}; "
                                 "D-798)"))
        barras = novas
    # os pedaços baixos iguais (dois negativos que passavam o degrau viram a mesma barra reta até ℓb além dele) saem
    # numa peça só, com as quantidades somadas (V209: os longos do P18 e do P19 no balanço rebaixado)
    saida: list[BarraViga] = []
    for b in barras:
        igual = next((o for o in saida if DEGRAU_DO_TOPO in b.descricao and DEGRAU_DO_TOPO in o.descricao
                      and (o.face, o.phi, o.papel, o.gancho_e, o.gancho_d) == (b.face, b.phi, b.papel, b.gancho_e,
                                                                              b.gancho_d)
                      and abs(o.s0 - b.s0) < 1e-6 and abs(o.s1 - b.s1) < 1e-6), None)
        if igual is None:
            saida.append(b)
        else:
            saida[saida.index(igual)] = dataclasses.replace(igual, qtd=igual.qtd + b.qtd,
                                                            mrd_barra=min(igual.mrd_barra, b.mrd_barra))
    return saida


@dataclass(frozen=True)
class BarraViga:
    face: str                         # INFERIOR, SUPERIOR ou PELE
    qtd: int
    phi: float                        # mm
    s0: float                         # m, começo do trecho reto (medida externa)
    s1: float
    gancho_e: float                   # cm, perna a 90° (0 = sem)
    gancho_d: float
    descricao: str
    mrd_barra: float = 0.0            # kN·m por barra (cobertura do diagrama)
    papel: str = ""                   # PRINCIPAL, COMPRIMIDA, PORTA ou PELE (V.6c3b)
    # armadura lateral do editor (pedido do Eng. Rodrigo, 23/11/2026): espaçamento acima e abaixo do CG (cm); 0 = as
    # barras igualmente espaçadas entre as camadas extremas, como a pele do cálculo
    s_acima: float = 0.0
    s_abaixo: float = 0.0
    # T.5N2d (29/11/2026): segunda dobra, paralela ao trecho reto, na ponta da perna (cm, com sinal: + para s
    # crescente); só a barra importada do TQS (V202 N4 da OBRA-5: 9 + 43 + 43 e −15 na ponta do fim, C=110)
    ponta_e: float = 0.0
    ponta_d: float = 0.0
    # CAL.3 (D-1736): ponta do porta-estribo ancorada pelo gancho calculado (no apoio extremo) ou pela perna mínima
    # (na ponta livre), como o reforço que ela substitui; ali o porta-estribo conta inteiro no MRd (`_fracao_porta`)
    ancorada_e: bool = False
    ancorada_d: bool = False
    # V.6c4b2 (D-2701): alturas próprias (cm, da face de baixo da seção) das barras de uma face lateral, quando um furo
    # separa os níveis da pele; vazia = igualmente espaçadas entre as camadas extremas
    alturas: tuple[float, ...] = ()

    @property
    def reto(self) -> float:
        """cm, trecho reto arredondado a 1 mm."""
        return round((self.s1 - self.s0) * CM, 1)

    @property
    def comprimento(self) -> int:
        """cm: soma das medidas externas, para cima (4.2 do padrão de desenho)."""
        return math.ceil(self.reto + self.gancho_e + self.gancho_d + abs(self.ponta_e) + abs(self.ponta_d) - 1e-6)

    def forma(self) -> tuple:
        pontas = (round(self.ponta_e), round(self.ponta_d))
        return (self.face, self.phi, self.comprimento, round(self.reto),
                tuple(sorted((round(self.gancho_e), round(self.gancho_d))))) + ((pontas,) if any(pontas) else ())


def alturas_da_pele(b: BarraViga, h: float, c: float) -> list[float]:
    """Alturas (cm, da face de baixo) das barras de pele de uma face, como na elevação do detalhe: as próprias, as da
    armadura lateral do editor (D-515) ou igualmente espaçadas entre os cobrimentos."""
    if b.alturas:
        return list(b.alturas)
    if b.s_acima > 0 and b.s_abaixo > 0:
        from estructo.vigas.juncao import posicoes_lateral
        return posicoes_lateral(h, c, b.s_acima, b.s_abaixo)
    n = b.qtd // 2
    return [c + (h - 2.0 * c) * (i + 1) / (n + 1) for i in range(n)]


PELE_CURTA = 0.20                     # m: pedaço de pele menor que isso, ao lado do furo, não sai (HIPÓTESE, D-2701)


def _fundo_da_viga(ent, s: float) -> float:
    """cm, a face de baixo da seção em s abaixo do topo mais alto da viga (negativa; D-411 e D-798)."""
    return -(ent.desnivel(s) + ent.secao(s)[1]) * CM


def _nivel_da_barra(b: BarraViga, ent) -> float:
    """D-2705: cm, o fundo a que a barra de baixo está junto (como `_fundo_da_viga`). A barra é reta e fica no concreto em toda a
    extensão: vale o fundo mais alto dos trechos por onde ela passa fora dos apoios; dentro deles o pilar ou a viga de
    apoio completam o concreto."""
    if not (ent.secoes or ent.desniveis):
        return _fundo_da_viga(ent, 0.5 * (b.s0 + b.s1))
    quebras = {s for s, *_r in ent.secoes} | {s for s, _d in ent.desniveis} | {s for ap in ent.apoios for s in (ap.s0, ap.s1)}
    xs = [b.s0] + sorted(s for s in quebras if b.s0 < s < b.s1) + [b.s1]
    meios = [0.5 * (p + q) for p, q in zip(xs, xs[1:]) if q - p > 1e-3]
    livres = [m for m in meios if not any(ap.s0 <= m <= ap.s1 for ap in ent.apoios)]
    return max(_fundo_da_viga(ent, m) for m in livres or [0.5 * (b.s0 + b.s1)])


def _topo_da_barra(b: BarraViga, ent) -> float:
    """D-4453: cm, o topo a que a barra de cima está junto (na medida de `_fundo_da_viga`): reta, ela fica sob o topo mais
    baixo dos trechos por onde passa fora dos apoios."""
    if not ent.desniveis:
        return -ent.desnivel(0.5 * (b.s0 + b.s1)) * CM
    quebras = {s for s, _d in ent.desniveis} | {s for ap in ent.apoios for s in (ap.s0, ap.s1)}
    xs = [b.s0] + sorted(s for s in quebras if b.s0 < s < b.s1) + [b.s1]
    meios = [0.5 * (p + q) for p, q in zip(xs, xs[1:]) if q - p > 1e-3]
    livres = [m for m in meios if not any(ap.s0 <= m <= ap.s1 for ap in ent.apoios)]
    return min(-ent.desnivel(m) * CM for m in livres or [0.5 * (b.s0 + b.s1)])


def alturas_no_corte(b: BarraViga, ent, s: float, c: float) -> list[float]:
    """Alturas (cm) das barras de pele `b` medidas da face de baixo da seção em s. A barra é reta: a altura dela é a da
    seção do meio do trecho (`alturas_da_pele`), mesmo onde a viga muda de altura."""
    m = 0.5 * (b.s0 + b.s1)
    d = _fundo_da_viga(ent, m) - _fundo_da_viga(ent, s)
    return [y + d for y in alturas_da_pele(b, ent.secao(m)[1] * CM, c)]


GANCHO_NO_DEGRAU_ATE = 50.0        # φ: apoio mais largo que isso (menos o cobrimento) dispensa o gancho no degrau (D-2705)


def degraus_do_fundo(ent, ini: float, fim: float) -> list[tuple[float, float, bool, ApoioViga | None]]:
    """D-2705: (a, b, funda à esquerda?, apoio) de cada degrau do fundo (≥ 1 cm): a e b são as faces do apoio interno em
    que ele cai, ou os dois a abscissa dele quando fica fora dos apoios."""
    saida = []
    internos = [ap for ap in sorted(ent.apoios, key=lambda a: a.s0) if ap.s0 > ini + 1e-6 and ap.s1 < fim - 1e-6]
    for ap in internos:
        saida.append((ap.s0, ap.s1, ap))
    for s in sorted({s for s, *_r in ent.secoes} | {s for s, _d in ent.desniveis}):
        if ini < s < fim and not any(ap.s0 - 1e-3 <= s <= ap.s1 + 1e-3 for ap in ent.apoios):
            saida.append((s, s, None))
    passos = [(a, b, _fundo_da_viga(ent, a - 1e-4), _fundo_da_viga(ent, b + 1e-4), ap) for a, b, ap in saida]
    return [(a, b, e < d, ap) for a, b, e, d, ap in passos if abs(e - d) >= DEGRAU_MINIMO * CM - 1e-6]


def dobrada_no_degrau_do_fundo(b: BarraViga, ent) -> bool:
    """D-2705: a barra de baixo tem numa ponta a perna que `interromper_no_degrau_do_fundo` pôs."""
    perto = 0.10                                      # m: mais que o cobrimento
    return any(b.gancho_d > 0.0 and abs(b.s1 - fim_) < perto if funda_esq else b.gancho_e > 0.0 and abs(b.s0 - ini_) < perto
               for ini_, fim_, funda_esq, _ap in degraus_do_fundo(ent, ent.s_inicio, ent.s_fim))


def interromper_no_degrau_do_fundo(barras: list[BarraViga], ent, pv, ini: float, fim: float, decalada, lb, compressao,
                                   avisos: list, comprimentos: list) -> None:
    """D-2705 (24/12/2026): onde o fundo da viga muda de cota, a barra de baixo do lado mais fundo não pode seguir para o
    lado mais raso (sairia do concreto). Como o TQS (desenhos de oito obras, `tools/bench/positivo_no_degrau_tqs.py`):

    - lado mais fundo: a barra que vai ao apoio segue até o cobrimento da face oposta e dobra para cima. A perna completa o
      ℓb,nec com gancho (9.4.2.5; As,calc/As,ef = Md positivo da decalada no apoio/MRd das que chegam), no mínimo a do
      gancho a 90° (9.4.2.3). Num apoio com mais de `GANCHO_NO_DEGRAU_ATE`·φ ela fica reta, como estava. O positivo
      cortado e o reforço só mudam se passariam da face oposta;
    - lado mais raso: nada muda; a barra entra reta no concreto do lado mais fundo.
    Barra «do lado mais fundo»: a que tem o meio nele. Degrau fora dos apoios, e no apoio quando além dele não haveria outra
    barra de baixo: a barra se parte em duas, a funda com o gancho até o cobrimento da face do degrau e a rasa ℓb para dentro do
    lado fundo (V126 e V102 da OBRA-2 no TQS: perna na altura toda e 52 cm de traspasse). `lb(φ)`: ℓb (m) embaixo; `compressao(apoio, qtd, φ)`: quanto (m) a barra que cobre a As′ do apoio
    passa da face, ou 0. Muda `barras` no lugar; repetir a chamada não
    muda mais nada, salvo com um degrau a menos de ℓb de outro, em que a barra do meio ainda pode encurtar."""
    c = pv.cobrimento
    for a, b, funda_esq, ap in degraus_do_fundo(ent, ini, fim):
        h_fundo = ent.secao(a - 1e-4 if funda_esq else b + 1e-4)[1] * CM
        perna_max = math.floor(h_fundo - 2 * c * CM - 2 * pv.phi_estribo / 10.0 + 1e-6)
        chegada, limite, sentido = (a, b - c, 1.0) if funda_esq else (b, a + c, -1.0)

        def ponta(x: BarraViga) -> float:
            return x.s1 if funda_esq else x.s0

        def do_lado_fundo(x: BarraViga) -> bool:
            if x.face != INFERIOR or x.papel not in (PRINCIPAL, PORTA):
                return False
            if (ponta(x) - chegada) * sentido <= 1e-6 or (chegada - (x.s0 if funda_esq else x.s1)) * sentido <= 1e-6:
                return False                          # não chega ao apoio, ou é toda do outro lado
            if ap is None:                            # ao menos ℓb no lado fundo
                return (chegada - (x.s0 if funda_esq else x.s1)) * sentido > lb(x.phi) + 1e-3
            return (ap.centro - (x.s0 + x.s1) / 2) * sentido > 0.0

        chegam = [x for x in barras if do_lado_fundo(x)]

        def fica(x: BarraViga) -> bool:
            """A cortada e o reforço que não passam da face oposta, e a barra num apoio largo, ficam retas."""
            return (ponta(x) - limite) * sentido <= 1e-6 and (
                "cortado" in x.descricao or "reforço" in x.descricao or largo > GANCHO_NO_DEGRAU_ATE * x.phi / 10.0)

        def parcela(x: BarraViga) -> float:           # a que fica reta conta pelo que ancorou além da face (9.4.2.5)
            return min(1.0, (ponta(x) - chegada) * sentido / lb(x.phi)) if fica(x) else 1.0

        largo = abs(limite - chegada) * CM if ap is not None else 0.0
        resiste = sum(x.qtd * x.mrd_barra * parcela(x) for x in chegam)
        md = max(0.0, extremo(decalada.x, decalada.m_max, a, b, maior=True)[1])
        razao = min(1.0, md / resiste) if resiste > 0.0 else 0.0
        # além da face oposta (ou do degrau), as barras que ficam; onde elas não cobrem, a barra cortada deixa uma rasa
        ficam = sorted((x.s0, x.s1) for x in barras if x.face == INFERIOR
                       and not any(x is y and (ponta(y) - limite) * sentido > 1e-6 for y in chegam))

        def descoberta(x: BarraViga) -> bool:
            """Algum trecho de mais de 1 cm entre o degrau e a ponta da barra ficaria sem barra de baixo."""
            de, ate = (b, x.s1) if funda_esq else (x.s0, a)
            for s0, s1 in ficam:
                if s0 <= de + 0.01:
                    de = max(de, s1)
            return ate > de + 0.01

        onde = f"em {ap.nome}" if ap is not None else f"no degrau em s = {_n(a, 2)} m"
        for x in chegam:
            if fica(x) or (ponta(x) - limite) * sentido <= 1e-6 and (x.gancho_d if funda_esq else x.gancho_e) > 0.0:
                continue                              # reta, ou já dobrada
            rotulo = f"{x.qtd} Ø{_b(x.phi)} inferior {onde}"
            # o porta-estribo que entra no MRd conta inteiro (`_fracao_porta`): a perna dele é a da As inteira
            razao_x = razao if x.papel == PRINCIPAL else float(md > 0.0)
            comp = compressao(ap, x.qtd, x.phi) if ap is not None else 0.0

            def dobrar(reto: float, ate: float) -> tuple[BarraViga, Ancoragem, float]:
                an_ = ancoragem(rotulo, pv.fck, x.phi, pv.fyk, True, razao_x, 1.0, reto, perna_max, pv.crit)
                p_ = float(min(an_.perna, perna_max))
                presa = x.papel == PRINCIPAL or an_.lb_nec <= reto + p_ + 1e-6
                return (replace(x, s1=round(ate, 4), gancho_d=p_, ponta_d=0.0, ancorada_d=presa) if funda_esq else
                        replace(x, s0=round(ate, 4), gancho_e=p_, ponta_e=0.0, ancorada_e=presa)), an_, p_

            reto = largo
            nova, an, perna = dobrar(reto, limite)
            if ap is not None and nova.comprimento > COMPRIMENTO_MAXIMO_CM:
                # 12 m: o trecho reto recua dentro do apoio se ainda passa 10φ da face (18.3.2.4) e a ancoragem cabe; senão a
                # barra segue até a face oposta e se emenda no vão (D-519)
                menor = reto
                for _ in range(8):
                    curta, an_c, perna_c = dobrar(menor, chegada + sentido * menor / CM)
                    if curta.comprimento <= COMPRIMENTO_MAXIMO_CM:
                        break
                    menor -= curta.comprimento - COMPRIMENTO_MAXIMO_CM
                if (curta.comprimento <= COMPRIMENTO_MAXIMO_CM and menor >= max(x.phi, comp * CM)
                        and an_c.lb_nec <= menor + perna_c + 1e-6):
                    nova, an, perna, reto = curta, an_c, perna_c, menor
                elif md <= 0.0 and comp <= 0.0:       # sem força a ancorar, vale a ponta reta 10φ além da face (18.3.2.4)
                    folga = (COMPRIMENTO_MAXIMO_CM - replace(x, **{"s1" if funda_esq else "s0": limite}).comprimento) / CM
                    ate = min((limite - chegada) * sentido, (limite - chegada) * sentido + folga)
                    if ate * CM >= x.phi:
                        k = next(i for i, y in enumerate(barras) if y is x)
                        barras[k] = replace(x, **{"s1" if funda_esq else "s0": round(chegada + sentido * ate, 4)})
                        continue
            # a rasa segue do degrau à ponta original, com ℓb para dentro do lado fundo: no degrau do vão, sempre que a barra
            # passa ℓb dele; nos outros casos, onde ficaria um trecho sem barra. São duas ancoragens independentes (9.4.2.5):
            # no degrau do vão, a rasa ancorada dos dois lados desenvolve ali a força toda e, a t dele, a soma das frações
            # (t + perna)/(0,7ℓb) + (ℓb − t)/ℓb não fica abaixo de 1: a perna não precisa ancorar sozinha
            alem = (ponta(x) - (b if funda_esq else a)) * sentido
            continua = alem > 0.01 and (ap is None and alem > lb(x.phi) + 1e-3 or descoberta(x))
            presa_la = alem > lb(x.phi) + 1e-3 or (x.gancho_d if funda_esq else x.gancho_e) > 0.0
            if razao_x > 0.0 and not (ap is None and continua and presa_la) and an.lb_nec > reto + perna + 1e-6:
                avisos.append(f"{rotulo}: no degrau do fundo a ancoragem com gancho pede ℓb,nec = {_n(an.lb_nec, 1)} cm "
                              f"e há {_n(reto + perna, 1)} cm. Conferir a ancoragem (D-2705).")
            k = next(i for i, y in enumerate(barras) if y is x)
            # com dois degraus próximos a rasa de um volta a ser cortada no outro: a funda já está ali, não se repete
            repetida = continua and any(
                y is not x and y.face == INFERIOR and (y.descricao, y.qtd, y.phi) == (nova.descricao, nova.qtd, nova.phi)
                and abs(y.s0 - nova.s0) < 1e-3 and abs(y.s1 - nova.s1) < 1e-3 for y in barras)
            barras[k] = nova
            if continua:
                l_b = lb(x.phi)
                rasa = (replace(x, s0=round(max(x.s0, b - l_b), 4), gancho_e=0.0, ponta_e=0.0, ancorada_e=False) if funda_esq
                        else replace(x, s1=round(min(x.s1, a + l_b), 4), gancho_d=0.0, ponta_d=0.0, ancorada_d=False))
                if rasa not in barras:
                    barras.insert(k + 1, rasa)
                if repetida:
                    del barras[k]
            comprimentos.append((rotulo, f"s = {_n(nova.s0, 3)} a {_n(nova.s1, 3)} m, perna {perna:g} cm",
                                 "o fundo da viga sobe do outro lado: a barra para no cobrimento "
                                 f"{'da face oposta do apoio' if ap is not None else 'da face do degrau'} e dobra para "
                                 f"cima (As,calc/As,ef = {_n(razao_x)}; 9.4.2.3, 9.4.2.5; D-2705)"
                                 + ("; a do trecho mais raso começa ℓb antes do degrau" if continua else "")))


def interromper_pele(barras: list[BarraViga], ent, c: float, phi_estribo: float
                     ) -> tuple[list[BarraViga], dict[str, float]]:
    """V.6c4b2 (D-2701): a pele que passaria pelo furo, ou a menos do cobrimento `c` (cm) dele, para a `c` das bordas;
    os outros níveis seguem inteiros. A pele junto de um furo fica com as alturas fixas (`BarraViga.alturas`), as mesmas
    na elevação, no corte e no 3D. Devolve as barras e, por furo, a área cortada (cm², as duas faces)."""
    c_pele = c + phi_estribo / 10.0
    cortada: dict[str, float] = {}

    def pedaco(b: BarraViga, niveis: list[float], **trecho) -> BarraViga:
        """Os `niveis` (cm, do topo mais alto da viga) da barra no trecho, medidos do fundo no meio dele."""
        p = replace(b, qtd=2 * len(niveis), **trecho)
        f0 = _fundo_da_viga(ent, 0.5 * (p.s0 + p.s1))
        return replace(p, alturas=tuple(round(y - f0, 6) for y in niveis))

    for f in ent.furos:
        z1 = -ent.desnivel(f.s) * CM - f.topo * CM
        z0 = z1 - f.altura * CM
        a, b_ = f.s - f.largura / 2.0 - c / CM, f.s + f.largura / 2.0 + c / CM
        novas = []
        for b in barras:
            if b.face != PELE or b.s1 <= a + 1e-6 or b.s0 >= b_ - 1e-6:
                novas.append(b)
                continue
            f0 = _fundo_da_viga(ent, f.s)
            niveis = [y + f0 for y in alturas_no_corte(b, ent, f.s, c_pele)]
            folga = c + b.phi / 20.0
            fere = [y for y in niveis if z0 - folga + 1e-6 < y < z1 + folga - 1e-6]
            if fere:
                cortada[f.nome] = cortada.get(f.nome, 0.0) + 2 * len(fere) * pm.area_barra(b.phi)
            ficam = [y for y in niveis if y not in fere]
            if ficam:
                novas.append(pedaco(b, ficam))
            if fere and a - b.s0 >= PELE_CURTA:
                novas.append(pedaco(b, fere, s1=a, gancho_d=0.0))
            if fere and b.s1 - b_ >= PELE_CURTA:
                novas.append(pedaco(b, fere, s0=b_, gancho_e=0.0))
        barras = novas
    return barras, cortada


@dataclass(frozen=True)
class EstriboViga:
    vao: int
    qtd: int
    phi: float                        # mm
    ramos: int
    s: float                          # cm
    b: float                          # cm, largura externa bw − 2c
    h: float                          # cm, altura externa h − 2c
    gancho: float                     # cm por ponta
    s0: float                         # m, trecho com estribos
    s1: float
    suspensao: str = ""               # V.6c1: nome da viga suspensa (vazio: estribos da cortante)
    aberto: bool = False              # D-407: U aberto em cima (fundo envolvendo a face tracionada de baixo)
    # D-406 (revisão de 18/11/2026, exemplo do escritório «69 N5 / 2x69 N6»): com 6 ramos, um estribo externo (a largura
    # toda, ramos 1 e 6) e dois internos iguais entrelaçados (ramos 2–4 e 3–5); D-1768: com 4 ramos importados do TQS,
    # um externo fechado (1 e 4) e um interno (2 e 3); «» nos demais (estribos iguais)
    papel: str = ""
    # estribo fechado (exemplo do escritório «9 N10 ø 8 C=155», 18/11/2026): o lado de cima sobreposto, as duas pontas
    # a 135° junto do canto de cima à direita; usado com torção (17.5.1.6: estribos fechados ancorados). C = normal + b
    fechado: bool = False
    # estribo em C (exemplo do escritório «2x9 N10 ø 8 C=76», 18/11/2026; D-413): cada posição com 2 peças em C
    # opostas (lado de cima, perna e lado de baixo), sem gancho, uma sobreposta à outra. C = 2b + h
    em_c: bool = False

    @property
    def comprimento(self) -> int:
        if self.em_c:
            return math.ceil(2 * self.b + self.h - 1e-6)
        if self.aberto:                                   # duas pernas, o fundo e um gancho em cada ponta de cima
            return math.ceil(2 * self.h + self.b + 2 * self.gancho - 1e-6)
        return math.ceil(2 * (self.b + self.h) + 2 * self.gancho + (self.b if self.fechado else 0.0) - 1e-6)

    @property
    def por_posicao(self) -> int:
        """Estribos fechados desta peça em cada posição: 1 com 2 ramos, 2 com 4 ramos; com 6 ramos, 1 externo e 2 internos;
        com 4 ramos do TQS em externo e interno (D-1768), 1 de cada."""
        if self.em_c:                                     # D-413: 2 peças em C por estribo fechado
            return 2 * max(1, self.ramos // 2)
        if self.papel == "externo":
            return 1
        if self.papel == "interno":
            return max(1, (self.ramos - 2) // 2)
        return max(1, self.ramos // 2)

    @property
    def posicoes(self) -> int:
        return self.qtd // self.por_posicao

    def forma(self) -> tuple:
        tipo = ("estribo em C" if self.em_c else "estribo aberto" if self.aberto else
                "estribo fechado" if self.fechado else "estribo")
        return (tipo, self.phi, self.comprimento, self.b, self.h)


DOBRADA = "dobrada"


@dataclass(frozen=True)
class DobradaViga:
    """Barra dobrada de suspensão (V.6c3a, D-294), em forma de cavalete invertido: trecho reto de cima (ancoragem),
    trecho inclinado de α para baixo, trecho reto de baixo sob a viga apoiada, trecho inclinado de volta e trecho reto
    de cima. Medidas no eixo da barra: s em m ao longo da viga; y e trechos em cm, y da face inferior."""
    qtd: int
    phi: float                        # mm
    alpha: float                      # graus
    s: float                          # m, meio do trecho reto de baixo (eixo da viga apoiada)
    reto_inf: float                   # cm
    reto_sup: float                   # cm, cada ponta
    y_inf: float                      # cm
    y_sup: float                      # cm
    suspensao: str                    # nome da viga suspensa

    @property
    def projecao(self) -> float:
        """cm, projeção horizontal de cada trecho inclinado: (y_sup − y_inf)·cotg α."""
        return (self.y_sup - self.y_inf) / math.tan(math.radians(self.alpha))

    @property
    def inclinado(self) -> float:
        """cm, cada trecho inclinado: (y_sup − y_inf)/sen α."""
        return (self.y_sup - self.y_inf) / math.sin(math.radians(self.alpha))

    @property
    def s0(self) -> float:
        return self.s - (self.reto_inf / 2.0 + self.projecao + self.reto_sup) / CM

    @property
    def s1(self) -> float:
        return self.s + (self.reto_inf / 2.0 + self.projecao + self.reto_sup) / CM

    @property
    def comprimento(self) -> int:
        """cm: soma das medidas no eixo, para cima (sem o arco das dobras, como nas demais peças)."""
        return math.ceil(self.reto_inf + 2.0 * self.inclinado + 2.0 * self.reto_sup - 1e-6)

    def pontos(self) -> list[tuple[float, float]]:
        """Polilinha do eixo da barra (s em m, y em cm), da ponta esquerda à direita."""
        a, b = self.reto_inf / 2.0 / CM, (self.reto_inf / 2.0 + self.projecao) / CM
        return [(self.s0, self.y_sup), (self.s - b, self.y_sup), (self.s - a, self.y_inf),
                (self.s + a, self.y_inf), (self.s + b, self.y_sup), (self.s1, self.y_sup)]

    def forma(self) -> tuple:
        return (DOBRADA, self.phi, self.comprimento, round(self.reto_inf), round(self.inclinado),
                round(self.reto_sup))


GRAMPO = "grampo"


@dataclass(frozen=True)
class GrampoViga:
    """Grampo de suspensão (D-405): U vertical aberto em cima, com o fundo abraçando a 1ª camada de baixo por dentro
    do estribo e as duas pernas subindo até a face de cima do estribo. `qtd` grampos igualmente espaçados de s0 a s1
    (zona da D-293). Medidas externas em cm, como nos estribos e nos exemplos do escritório (80 + 25 + 80 = 185)."""
    qtd: int
    phi: float                        # mm
    s0: float                         # m, zona dos grampos
    s1: float
    largura: int                      # cm, fundo do U
    perna: int                        # cm, cada perna
    suspensao: str                    # nome da viga suspensa
    gancho: int = 0                   # cm, dobra a 90° na ponta de cada perna (0 = sem)

    @property
    def s(self) -> float:
        """cm, espaçamento dos grampos na zona."""
        return (self.s1 - self.s0) * CM / self.qtd

    @property
    def comprimento(self) -> int:
        return 2 * (self.perna + self.gancho) + self.largura

    def forma(self) -> tuple:
        return (GRAMPO, self.phi, self.comprimento, self.largura, self.perna, self.gancho)


@dataclass(frozen=True)
class GrampoAncoragem:
    """Grampo horizontal de ancoragem dos positivos num apoio extremo (D-409; critério K4 do TQS, docs.tqs.com.br id
    3572): U no plano horizontal, com a curva junto à face de fora do apoio (no cobrimento) e as duas pernas entrando no
    vão por fora das barras longitudinais. s0 e s1 (m) são as pontas do grampo ao longo da viga; `sentido` = +1 com o
    vão à direita."""
    apoio: str
    qtd: int
    phi: float                        # mm
    s0: float
    s1: float
    sentido: int
    perna: int                        # cm
    largura: int                      # cm, entre as pernas (medida externa)
    face: str = "inferior"            # D-414: «superior» no negativo do apoio extremo (exemplo V213 do escritório)

    @property
    def comprimento(self) -> int:
        return 2 * self.perna + self.largura

    def forma(self) -> tuple:
        return ("grampo de ancoragem", self.phi, self.comprimento, self.largura, self.perna)


@dataclass(frozen=True)
class DobradaCortante:
    """V.6c3c: um plano de barras dobradas da cortante (D47 do VigaCalc, `armacao.Dobrada`): trecho reto de cima
    voltado para o apoio, inclinado de α e trecho reto de baixo voltado para o vão. s em m; y e trechos em cm."""
    qtd: int
    phi: float                        # mm
    alpha: float                      # graus
    s_sup: float                      # m, dobra de cima
    s_inf: float                      # m, dobra de baixo
    y_sup: float                      # cm, da face inferior
    y_inf: float
    reto_sup: float                   # cm, para o lado do apoio
    reto_inf: float                   # cm, para o lado do vão
    gancho_sup: float = 0.0           # cm, perna a 90° na ponta de cima (0 = sem)
    apoio: str = ""

    @property
    def sentido(self) -> int:
        """+1 com o vão à direita (apoio à esquerda); −1 ao contrário."""
        return 1 if self.s_inf >= self.s_sup else -1

    @property
    def inclinado(self) -> float:
        return (self.y_sup - self.y_inf) / math.sin(math.radians(self.alpha))

    @property
    def comprimento(self) -> int:
        return math.ceil(self.reto_sup + self.inclinado + self.reto_inf + self.gancho_sup - 1e-6)

    @property
    def s0(self) -> float:
        return min(p[0] for p in self.pontos())

    @property
    def s1(self) -> float:
        return max(p[0] for p in self.pontos())

    def pontos(self) -> list[tuple[float, float]]:
        """Polilinha do eixo (s em m, y em cm), da ponta de cima à de baixo."""
        k = self.sentido
        ponta = self.s_sup - k * self.reto_sup / CM
        pts = [(ponta, self.y_sup - self.gancho_sup)] if self.gancho_sup else []
        return pts + [(ponta, self.y_sup), (self.s_sup, self.y_sup), (self.s_inf, self.y_inf),
                      (self.s_inf + k * self.reto_inf / CM, self.y_inf)]

    def forma(self) -> tuple:
        return ("dobrada cortante", self.phi, self.comprimento, round(self.reto_sup), round(self.inclinado),
                round(self.reto_inf), round(self.gancho_sup))


@dataclass(frozen=True)
class PilarNascendo:
    """Pilar que nasce sobre a viga (D-410): nome e faces em s (m, ao longo do eixo da viga), para o desenho."""
    nome: str
    s0: float
    s1: float
    largura: float = 0.0              # m, dimensão da seção na direção transversal à viga (0 = desconhecida)


@dataclass(frozen=True)
class PecaFuro:
    """Uma peça do reforço de um furo (V.6c4b2, exemplo V5 do escritório): barra reta («barra») ou estribo fechado
    («estribo», b × h externos, ganchos de `gancho` cm). `papel`: «sup»/«inf» (barras acima e abaixo do furo, estribos
    dos banzos) ou «suspensao» (estribos dos dois lados, toda a altura). Medidas em cm."""
    furo: str
    papel: str
    tipo: str
    qtd: int
    phi: float
    reto: float = 0.0
    b: float = 0.0
    h: float = 0.0
    gancho: float = 0.0
    ancoragem: float = 0.0            # barra: trecho além de cada borda do furo
    # FR.6b: estribo de suspensão de 4 ramos = 2 estribos entrelaçados por posição (D-406); `qtd` conta as peças
    ramos: int = 2

    @property
    def por_posicao(self) -> int:
        """Estribos fechados em cada posição (1 com 2 ramos, 2 com 4 ramos)."""
        return max(1, self.ramos // 2)

    @property
    def comprimento(self) -> int:
        if self.tipo == "barra":
            return math.ceil(self.reto - 1e-6)
        return math.ceil(2 * (self.b + self.h) + 2 * self.gancho - 1e-6)

    def forma(self) -> tuple:
        return ("furo", self.furo, self.papel, self.tipo, self.phi, self.comprimento)


@dataclass(frozen=True)
class FuroArmado:
    """Furo com o reforço detalhado (V.6c4b2): centro em s (m), dimensões em cm, `faixa` de cada lado com os estribos
    de suspensão (cm) e as peças. Os estribos da viga ficam interrompidos em [s − a/2 − faixa, s + a/2 + faixa]."""
    nome: str
    s: float
    largura: float
    altura: float
    topo: float                       # cm, do topo da viga ao topo do furo
    circular: bool
    hs: float
    hi: float
    faixa: float
    pecas: tuple[PecaFuro, ...]

    @property
    def regiao(self) -> tuple[float, float]:
        r = (self.largura / 2.0 + self.faixa) / CM
        return self.s - r, self.s + r

    def peca(self, papel: str, tipo: str) -> PecaFuro | None:
        return next((p for p in self.pecas if p.papel == papel and p.tipo == tipo), None)


@dataclass
class ArmacaoViga:
    viga: str
    barras: list[BarraViga]
    estribos: list[EstriboViga]
    ancoragens: list[Ancoragem]
    comprimentos: list[tuple[str, str, str]]          # (peça, trecho, como foi obtido)
    avisos: list[str]
    aco: str                                          # «50A» ou «60A»
    aco_estribo: str
    marcas: dict[int, int] = field(default_factory=dict)          # id(peça) → N
    dobradas: list[DobradaViga] = field(default_factory=list)     # V.6c3a: barras dobradas de suspensão
    dobradas_cortante: list[DobradaCortante] = field(default_factory=list)     # V.6c3c
    apoiadas: list = field(default_factory=list)                  # CargaIndireta suspensas (projeção no desenho)
    grampos: list[GrampoViga] = field(default_factory=list)       # D-405: grampos de suspensão
    grampos_ancoragem: list[GrampoAncoragem] = field(default_factory=list)   # D-409
    pilares_nascendo: list[PilarNascendo] = field(default_factory=list)      # D-410: só no desenho
    furos: list[FuroArmado] = field(default_factory=list)                    # V.6c4b2: reforço dos furos
    pele_cortada: dict[str, float] = field(default_factory=dict)             # D-2701: cm² de pele cortada por furo
    sem_comprimida: tuple[str, ...] = ()       # V.8f: apoios em que a As′ não coube embaixo (com aviso)
    # T.5N2d (29/11/2026): «TQS» na armação importada do desenho do TQS (`tqs.armadura_vigas`): as posições e os números
    # são os do TQS; o processamento não acrescenta peças (suspensão) nem renumera
    origem: str = ""
    # T.5N2d: aço de cada posição (N → «50A»/«60A») quando não é o da armação: a viga importada do TQS tem estribos de
    # dois aços (OBRA-5 V204: N10 ø5 CA-60, N11 ø6,3 CA-50) e barras de CA-60 (V207 N2 ø5)
    acos: dict[int, str] = field(default_factory=dict)

    def numerar(self) -> None:
        """N1, N2, ...: em cima, embaixo (da esquerda para a direita), barras dobradas, estribos e pele; peças da
        mesma forma ficam com o mesmo número (`Armacao.numerar` do VigaCalc)."""
        ordem = {SUPERIOR: 0, INFERIOR: 1, PELE: 3}
        numeros: dict[tuple, int] = {}
        self.marcas = {}
        for b in sorted(self.barras, key=lambda b: (ordem[b.face], b.s0)):
            if b.face != PELE:
                self.marcas[id(b)] = numeros.setdefault(b.forma(), len(numeros) + 1)
        for d in sorted([*self.dobradas_cortante, *self.dobradas], key=lambda d: d.s0):
            self.marcas[id(d)] = numeros.setdefault(d.forma(), len(numeros) + 1)
        for g in sorted([*self.grampos, *self.grampos_ancoragem], key=lambda g: g.s0):
            self.marcas[id(g)] = numeros.setdefault(g.forma(), len(numeros) + 1)
        for e in sorted(self.estribos, key=lambda e: e.s0):
            self.marcas[id(e)] = numeros.setdefault(e.forma(), len(numeros) + 1)
        for b in self.barras:
            if b.face == PELE:
                self.marcas[id(b)] = numeros.setdefault(b.forma(), len(numeros) + 1)
        # os furos por último, cada peça com o seu número (V5 do escritório: F8 → N7 a N11, F10 → N12 a N16)
        for f in sorted(self.furos, key=lambda f: f.s):
            for p in f.pecas:
                self.marcas[id(p)] = numeros.setdefault(p.forma(), len(numeros) + 1)

    def marca(self, peca) -> int:
        return self.marcas[id(peca)]

    def aco_de(self, peca) -> str:
        """Aço da peça: o da posição dela (`acos`, T.5N2d) ou o da armação (o dos estribos para estribo), trocado pelo
        aço que tem a bitola da peça quando ele não a tem (NBR 7480: ø6,3 só em CA-50, ø5 só em CA-60). Os estribos
        de uma viga podem ter bitolas diferentes por vão e o aço dos estribos é um só (OBRA-2 V104: ø5 e ø6,3)."""
        proprio = (getattr(self, "acos", None) or {}).get(self.marcas.get(id(peca)))
        escolhido = proprio or (self.aco_estribo if isinstance(peca, EstriboViga) else self.aco)
        return ferros.aco_da_bitola(peca.phi, escolhido)

    # PG.8 (28/11/2026): as `marcas` são chaveadas pelo id() das peças, que muda quando a armação passa de um processo
    # de trabalho ao principal (pickle). Na ida, cada chave vira o lugar da peça (lista e índice); na volta, o id da
    # peça recriada. O número de cada peça é o mesmo; uma marca sem peça na armação (não acontece) se perde.
    def _pecas_com_lugar(self):
        for nome in ("barras", "dobradas_cortante", "dobradas", "grampos", "grampos_ancoragem", "estribos"):
            for i, p in enumerate(getattr(self, nome)):
                yield (nome, i), p
        for k, f in enumerate(self.furos):
            for i, p in enumerate(f.pecas):
                yield ("furos", k, i), p

    def __getstate__(self):
        estado = dict(self.__dict__)
        lugar = {}
        for lg, p in self._pecas_com_lugar():
            lugar.setdefault(id(p), lg)
        # na ordem das marcas (a da numeração), para a armação recriada ficar igual também na ordem
        estado["marcas"] = [(lugar[k], n) for k, n in self.marcas.items() if k in lugar]
        return estado

    def __setstate__(self, estado):
        lugares = estado.pop("marcas", [])
        self.__dict__.update(estado)
        pecas = dict(self._pecas_com_lugar())
        self.marcas = {id(pecas[lugar]): n for lugar, n in lugares if lugar in pecas}

    def posicoes(self) -> list[ferros.Posicao]:
        """Uma `ferros.Posicao` por marca, com as quantidades somadas, para a tabela de ferros (`tabela_aco`)."""
        por: dict[int, list] = {}
        face = {INFERIOR: "inf", SUPERIOR: "sup", PELE: ""}
        for b in self.barras:
            linha = por.setdefault(self.marca(b), [self.aco_de(b), b.phi, 0, b.comprimento, face[b.face]])
            linha[2] += b.qtd
        for d in [*self.dobradas_cortante, *self.dobradas, *self.grampos, *self.grampos_ancoragem]:
            linha = por.setdefault(self.marca(d), [self.aco_de(d), d.phi, 0, d.comprimento, ""])
            linha[2] += d.qtd
        for e in self.estribos:
            linha = por.setdefault(self.marca(e), [self.aco_de(e), e.phi, 0, e.comprimento, ""])
            linha[2] += e.qtd
        for f in self.furos:
            for p in f.pecas:
                aco = ferros.aco_da_bitola(p.phi, self.aco if p.tipo == "barra" else "60A")
                linha = por.setdefault(self.marca(p), [aco, p.phi, 0, p.comprimento, ""])
                linha[2] += p.qtd
        return [ferros.Posicao(self.viga, n, aco, phi, qtd, comp, face=f)
                for n, (aco, phi, qtd, comp, f) in sorted(por.items())]


def tabela(arm: ArmacaoViga, origem, escala: float, perdas: float = ferros.PERDAS_PADRAO) -> tabela_aco.DesenhoTabela:
    """Tabela de ferros e resumo de aço da viga pelo módulo único da família (`tabela_aco.desenho`)."""
    pos = arm.posicoes()
    return tabela_aco.desenho([(arm.viga, ferros.tabela_ferros(pos))], ferros.resumo_aco(pos, perdas), origem, escala)


# ---------------------------------------------------------------- leitura dos diagramas


def _intervalo(xs: tuple[float, ...], ys: tuple[float, ...], s_ref: float, dentro):
    """Trecho contínuo em torno de s_ref onde dentro(y) vale, com as pontas na reta entre as amostras (o cruzamento
    do limite): (índice inicial, índice final, função do cruzamento), ou None se o ponto de s_ref não está dentro."""
    i = min(range(len(xs)), key=lambda k: (abs(xs[k] - s_ref), not dentro(ys[k])))
    if not dentro(ys[i]):
        return None

    def cruza(a: int, b: int, lim: float) -> float:
        ya, yb = ys[a], ys[b]
        if abs(yb - ya) < 1e-15:
            return xs[b]
        return xs[a] + (lim - ya) / (yb - ya) * (xs[b] - xs[a])

    j = k = i
    while j > 0 and dentro(ys[j - 1]):
        j -= 1
    while k < len(xs) - 1 and dentro(ys[k + 1]):
        k += 1
    return j, k, cruza


def _trecho(xs, ys, s_ref: float, limite: float, positivo: bool) -> tuple[float, float] | None:
    """[xa, xb] em torno de s_ref onde y > limite (positivo) ou y < −limite (negativo)."""
    if positivo:
        def dentro(y):
            return y > limite + TOL
        lim = limite
    else:
        def dentro(y):
            return y < -limite - TOL
        lim = -limite
    r = _intervalo(xs, ys, s_ref, dentro)
    if r is None:
        return None
    j, k, cruza = r
    xa = cruza(j, j - 1, lim) if j > 0 else xs[0]
    xb = cruza(k, k + 1, lim) if k < len(xs) - 1 else xs[-1]
    return xa, xb


def _al_lados(a_ls: list[float]) -> str:
    """aℓ (cm) dos dois lados do apoio para a memória: um número se iguais, «esq. / dir.» se não (D-2362)."""
    e, d = (_n(x * CM, 1) for x in a_ls)
    return e if e == d else f"{e} (esq.) / {d} (dir.)"


def _trecho_negativo_no_apoio(xs, m_min, s_apoio: float) -> tuple[float, float]:
    """Trecho do negativo (cap = 0) em torno do apoio. Sem momento negativo nenhum no apoio (envoltória ≥ 0 ali, só a
    armadura mínima do apoio), o trecho é o próprio apoio e a barra sai com aℓ + ℓb de cada lado, como o negativo
    mínimo de qualquer apoio (OBRA-4, 06/12/2026: a armação quebrava com o trecho None)."""
    return _trecho(xs, m_min, s_apoio, 0.0, False) or (s_apoio, s_apoio)


def _camadas(arr: dt.Arranjo, h: float) -> list[fx.Camada]:
    """Camadas do arranjo com a profundidade a partir da fibra comprimida (cm)."""
    por: dict[float, int] = {}
    for b in arr.barras:
        por[round(b.prof, 6)] = por.get(round(b.prof, 6), 0) + 1
    a1 = pm.area_barra(arr.phi)
    return [fx.Camada(k * a1, h - p) for p, k in por.items()]


# ---------------------------------------------------------------- armação


def secao_minima(ent) -> tuple[float, float]:
    """(bw, h) em cm: a da viga ou, com variação de seção (D-411), a menor largura e a menor altura."""
    if not ent.secoes:
        return ent.b * CM, ent.h * CM
    return min(b for _s, b, _h in ent.secoes) * CM, min(h for _s, _b, h in ent.secoes) * CM


def secao_no_ponto(ent, x: float | None) -> tuple[float, float]:
    """D-4453: (bw, h) em cm da seção que resiste em x: a efetiva do trecho (14.6.2.3; a parte que abre em 1:2 a cada
    0,5 cm, para baixo) ou, entre as faces de um apoio, a menor dos dois lados (D-411). Sem x, a `secao_minima`."""
    caixa, h = secao_minima(ent)
    if x is None or not (ent.secoes or ent.desniveis):
        return caixa, h
    ap = next((a for a in ent.apoios if a.s0 - 1e-9 <= x <= a.s1 + 1e-9), None)
    if ap is not None:
        return tuple(v * CM for v in ent.secao_apoio(ap))
    inteira, efetiva = ent.secao(x), ent.secao_efetiva(x)
    b_, h_ = (v * CM if v >= t - 1e-9 else math.floor(2.0 * v * CM + 1e-6) / 2.0 for v, t in zip(efetiva, inteira))
    return max(b_, caixa), h_                          # a altura comum pode ser menor que as dos dois lados


def fck_das_barras(ent, pv, topo: bool) -> float:
    """PRE.6d (D-2923): MPa, o concreto em volta das barras da face; em cima, com capa, o menos resistente dos dois."""
    capa = ent.peca.fck_capa if topo and ent.peca is not None else 0.0
    return min(pv.fck, capa) if capa else pv.fck


def concreto_da_mesa(ent, pv) -> fx.Concreto:
    """PRE.6d (D-2923): o concreto da mesa comprimida no positivo; o menos resistente quando ela é moldada no local."""
    local = ent.peca.fck_topo if ent.peca is not None else 0.0
    return fx.concreto(min(pv.fck, local) if local else pv.fck, pv.crit)


def capacidade(res: ResultadoViga, par: ParametrosArmacao = ParametrosArmacao()):
    """Função (face, n) → MRd (kN·m) de n barras φ `phi_long` na face, pelo arranjo real em camadas (17.2.2): é a
    capacidade usada na cobertura, em vez da soma linear MRd·k/n por barra do VigaCalc, que superestima quando mais
    barras baixam o d. Com n = 1, metade do MRd de 2 (a favor da segurança: o braço de alavanca de 1 é maior). None
    quando nenhum arranjo de 2 a n barras cabe na seção dentro do limite de ductilidade x/d (14.6.4.3) e da taxa
    máxima As ≤ 4 % Ac (17.3.5.2.4); com barras demais para esses limites, vale o maior MRd dos arranjos que os
    atendem (as barras a mais não contam), e o reforço que não passa disso vira aviso.
    Com variação de seção, em x vale a seção dali (`secao_no_ponto`, D-4453); sem x, a menor da viga (D-411).
    D-2707: na seção em que nem 2 barras φ `phi_long` valem (viga de 10 cm, ou baixa e estreita), `cap.finas` dá o MRd da
    mesma área em barras da maior bitola menor de que 2 valem; sem isso, 2 ø10 bem colocados «resistiam 0,00»."""
    ent, pv = res.entrada, res.parametros
    conc, aco = fx.concreto(pv.fck, pv.crit), fx.aco(pv.fyk, pv.crit)
    conc_mesa = concreto_da_mesa(ent, pv)
    memo: dict[tuple, float | None] = {}
    apoios = sorted(ent.apoios, key=lambda a: a.s0)

    def mesa_em(face: str, x: float | None, h: float) -> tuple[float, float] | None:
        """VT.1 (D-1631): (abas, hf) em cm da mesa comprimida no positivo em x (a da seção de flexão do vão, ou a
        do apoio que contém x); None sem x ou sem mesa, e em cima, fora a viga invertida (D-3153: abas, hf, bw, h)."""
        if face == SUPERIOR and x is not None and ent.mesas_inf:
            # D-3153: em cima, a seção do vão de x (b e h dele) com a mesa de baixo comprimida
            v = ent.vao_em(x)
            (b_, h_), m = ent.secao_vao(v), ent.mesa_inf_vao(v)
            m = m if m is not None and m[1] < h_ else (0.0, 0.0)
            return round(m[0] * CM, 6), round(m[1] * CM, 6), round(ent.alma(b_) * CM, 6), round(h_ * CM, 6)
        if face != INFERIOR or x is None or not ent.mesas:
            return None
        ap = next((a for a in apoios if a.s0 - 1e-9 <= x <= a.s1 + 1e-9), None)
        m = mesa_flexao(ent, x, ap)
        if m is None or not 0.0 < m[1] * CM < h:
            return None
        return round(m[0] * CM, 6), round(m[1] * CM, 6)

    def bruto(face: str, n: int, outros: tuple[int, float], bh, mesa=None, phi: float = pv.phi_long) -> float | None:
        chave = (face, n, outros, bh, mesa, phi)
        if chave not in memo:
            caixa, h = bh
            bw = ent.alma(caixa / CM) * CM
            try:
                arr, princ = arranjo_misto(n, phi, outros, ent.largura_das_barras(caixa / CM, face == INFERIOR) * CM,
                                           pv.cobrimento * CM, pv.phi_estribo, par.brita, par.vibrador_na(face))
                if face == SUPERIOR and mesa is not None:
                    sec_ = fx.secao(mesa[2], mesa[3], inf=(mesa[2] + mesa[0], mesa[1]) if mesa[0] > 0.0 else None)
                else:
                    sec_ = fx.secao(bw, h) if mesa is None else fx.secao(bw, h, bw + mesa[0], mesa[1])
                ver = fx.verificar(sec_, _camadas_de(princ, phi, sec_.h), conc if mesa is None or face == SUPERIOR else conc_mesa, aco,
                                   positivo=face == INFERIOR,
                                   crit=pv.crit)
                # x/d além do limite de ductilidade (14.6.4.3) ou As > taxa máxima (17.3.5.2.4): não vale
                area = n * pm.area_barra(phi)
                aceita = ver.ductil and area <= pv.crit.rho_max * bw * h + 1e-9
                memo[chave] = ver.mrd / CM if aceita else None
            except (dt.ErroDetalhamento, fx.ErroEntrada):
                memo[chave] = None                     # as n barras (com as outras da face) não cabem na seção
        return memo[chave]

    def finas(face: str, n: float, outros: tuple[int, float] = (0, 0.0), x: float | None = None) -> float | None:
        """MRd (kN·m) da área de n barras φ `phi_long`, pela maior bitola menor de que 2 barras valem na seção: linear
        entre números inteiros de barras, como `_cap_equivalente`; 2 barras valem até o limite dos arranjos aceitos."""
        bh = secao_no_ponto(ent, x)
        mesa = mesa_em(face, x, bh[1])
        for phi in sorted((b for b in pm.BITOLAS_MM if b < pv.phi_long - 1e-9), reverse=True):
            c2 = bruto(face, 2, outros, bh, mesa, phi)
            if c2 is None:
                continue
            m = n * pm.area_barra(pv.phi_long) / pm.area_barra(phi)
            pontos = [0.0, 0.5 * c2, c2]
            while len(pontos) - 1 < m - 1e-9:
                c = bruto(face, len(pontos), outros, bh, mesa, phi)
                if c is None:
                    return max(pontos)
                pontos.append(max(c, pontos[-1]))
            lo = min(math.floor(m + 1e-9), len(pontos) - 1)
            return pontos[lo] if lo == len(pontos) - 1 else pontos[lo] + (m - lo) * (pontos[lo + 1] - pontos[lo])
        return None

    def cap(face: str, n: int, outros: tuple[int, float] = (0, 0.0), x: float | None = None) -> float | None:
        """MRd (kN·m) de n barras na face; com x, embaixo, com a mesa da seção T em x (VT.1, D-1631)."""
        if n <= 0:
            return 0.0
        bh = secao_no_ponto(ent, x)
        mesa = mesa_em(face, x, bh[1])
        if n == 1:
            c2 = bruto(face, 2, outros, bh, mesa)
            return None if c2 is None else 0.5 * c2
        if (face, -n, outros, bh, mesa) not in memo:        # memo da envoltória dos arranjos válidos (chave negativa)
            validos = [v for v in (bruto(face, m, outros, bh, mesa) for m in range(2, n + 1)) if v is not None]
            memo[(face, -n, outros, bh, mesa)] = max(validos) if validos else None
        return memo[(face, -n, outros, bh, mesa)]
    cap.finas = finas
    return cap


def arranjo_misto(n: int, phi: float, outros: tuple[int, float], bw: float, c: float, phi_t: float,
                  brita: float, vibrador: float = 0.0) -> tuple[dt.Arranjo, list[dt.Barra]]:
    """V.6c3b: arranjo das n barras principais φ junto com as outras barras da face que passam no mesmo ponto
    (`outros` = (k, maior φ) de As′ e porta-estribos), todas com o maior φ no espaçamento (18.3.2.2). As principais
    ficam, a favor da segurança, nas n posições mais afastadas da face tracionada (o menor d); numa camada só, todas
    têm o mesmo d e nada muda. Devolve o arranjo e as posições das principais."""
    k, phi_o = outros
    arr = dt.arranjar(n + k, max(phi, phi_o) if k else phi, bw, c, phi_t, brita, vibrador)
    return arr, sorted(arr.barras, key=lambda b: -b.prof)[:n]


def _camadas_de(posicoes: list[dt.Barra], phi: float, h: float) -> list[fx.Camada]:
    """Camadas (17.2.2) das posições dadas, cada uma com a área de uma barra φ, profundidade da fibra comprimida."""
    por: dict[float, int] = {}
    for b in posicoes:
        por[round(b.prof, 6)] = por.get(round(b.prof, 6), 0) + 1
    a1 = pm.area_barra(phi)
    return [fx.Camada(k * a1, h - p) for p, k in por.items()]


def _fracao_porta(b: BarraViga, x: float, lb_porta) -> float:
    """D-1732: fração da força de escoamento que o porta-estribo desenvolve em x (0 a 1): a tensão cresce ao longo da
    ancoragem a partir da ponta, σs/fyd = dist/ℓb (9.4.2.4 e 9.4.2.5, ℓb,nec = ℓb·As,calc/As,ef), e nada antes de
    ℓb,mín = máx(0,3·ℓb; 10φ; 100 mm). 0 sem o critério ou fora do porta-estribo. CAL.3 (D-1736): a ponta ancorada
    pelo gancho (`ancorada_e`/`ancorada_d`) não conta como ponta: a distância vem só da outra."""
    if lb_porta is None or b.papel != PORTA or not b.s0 - 1e-6 <= x <= b.s1 + 1e-6:
        return 0.0
    return _fracao_da_barra(b, x, lb_porta, b.ancorada_e, b.ancorada_d)


def _fracao_reta(b: BarraViga, x: float, lb_m, ancorada_e: bool, ancorada_d: bool) -> float:
    """Fração da força de escoamento que a barra desenvolve em x, pela ponta reta que ancora menos (`_fracao_porta`);
    a ponta ancorada (gancho) não conta. `lb_m`: ℓb em m, um número ou o par (ponta esquerda, ponta direita), D-4453."""
    lb_e, lb_d = lb_m if isinstance(lb_m, tuple) else (lb_m, lb_m)
    menor = 1.0
    for presa, dist, l_b in ((ancorada_e, x - b.s0, lb_e), (ancorada_d, b.s1 - x, lb_d)):
        if presa:
            continue
        if l_b <= 0.0 or dist < max(0.3 * l_b, 10 * b.phi / 1000.0, 0.10) - 1e-9:
            return 0.0
        menor = min(menor, dist / l_b)
    return menor


def _fracao_da_barra(b: BarraViga, x: float, lb_face, ancorada_e: bool, ancorada_d: bool) -> float:
    """`_fracao_reta` com o ℓb de cada ponta pela seção do trecho em que ela ancora (`_lb_porta`, D-4453)."""
    das_pontas = getattr(lb_face, "das_pontas", None)
    return _fracao_reta(b, x, das_pontas(b, x) if das_pontas is not None else lb_face(b.phi, b.face), ancorada_e, ancorada_d)


def _fracao_principal(b: BarraViga, x: float, lb_face) -> float:
    """D-2745: fração da força de escoamento que a barra principal de cima desenvolve em x. A ponta reta desenvolve a
    tensão ao longo do ℓb (9.4.2.4 e 9.4.2.5, como o porta-estribo da D-1732); a ponta com gancho está ancorada (a
    `Ancoragem` do apoio extremo a confere à parte). Só em cima: embaixo, a ponta no apoio tem regra própria (18.3.2.4).
    `lb_face` None: conta inteira."""
    if lb_face is None or b.face != SUPERIOR:
        return 1.0
    return _fracao_da_barra(b, x, lb_face, b.gancho_e > 0.0, b.gancho_d > 0.0)


def _porta_ancorado(b: BarraViga, x: float, lb_porta) -> bool:
    """D-1732: o porta-estribo entra no MRd em x (fração > 0, `_fracao_porta`)."""
    return _fracao_porta(b, x, lb_porta) > 0.0


def outros_na_face(barras: list[BarraViga], face: str, x: float, lb_porta=None) -> tuple[int, float]:
    """(k, maior φ) das barras da face que passam em x e não entram no MRd: As′ e porta-estribos (V.6c3b), menos os
    porta-estribos ancorados que já contam no MRd (D-1732, `lb_porta`)."""
    aqui = [b for b in barras if b.face == face and b.papel in (COMPRIMIDA, PORTA) and b.s0 - 1e-6 <= x <= b.s1 + 1e-6
            and not _porta_ancorado(b, x, lb_porta)]
    return sum(b.qtd for b in aqui), max((b.phi for b in aqui), default=0.0)


def _n_barras(barras: list[BarraViga], face: str, x: float) -> int:
    """Barras principais (as que entram no MRd: mrd_barra > 0) da face que passam em x."""
    return sum(b.qtd for b in barras if b.face == face and b.mrd_barra > 0 and b.s0 - 1e-6 <= x <= b.s1 + 1e-6)


POSITIVO_NO_APOIO_MINIMO = 0.1     # kN·m; até aí é resíduo da análise (0,01 tf·m, a última casa das listagens, D-2704)


def _zonas_do_positivo(barras: list[BarraViga], res: ResultadoViga, par: ParametrosArmacao) -> list[tuple[float, float]]:
    """CAL.17 (D-2704): os apoios internos com momento positivo (envoltória sem decalar) mais dois ℓb da maior das
    principais de baixo para cada lado (até onde vai a ponta emendada). Neles a barra de baixo só conta pela fração já ancorada (9.4.2.5). Vazia com a regra desligada."""
    if not par.positivo_continuo_no_apoio:
        return []
    ent, env, lb_face = res.entrada, res.envoltoria, _lb_porta(res)
    ini, fim = ent.s_inicio + res.parametros.cobrimento, ent.s_fim - res.parametros.cobrimento
    z = 2.0 * max((lb_face(b.phi, INFERIOR) for b in barras if b.face == INFERIOR and b.mrd_barra > 0), default=0.0)
    return [(ap.s0 - z, ap.s1 + z) for ap in ent.apoios if _apoio_com_positivo(ap, ent, env, ini, fim)]


def _apoio_com_positivo(ap: ApoioViga, ent, env, ini: float, fim: float) -> bool:
    """Apoio interno, fora da raiz de balanço (o reforço da V.6b já traspassa ali), com momento positivo entre as faces
    (sem contar o resíduo de quase zero, `POSITIVO_NO_APOIO_MINIMO`)."""
    if ap.s0 <= ini + 1e-6 or ap.s1 >= fim - 1e-6:
        return False
    if any(v.balanco and (v.apoio_esq is ap or v.apoio_dir is ap) for v in ent.vaos):
        return False
    return extremo(env.x, env.m_max, ap.s0, ap.s1, maior=True)[1] > POSITIVO_NO_APOIO_MINIMO


def _fator_da_altura(res: ResultadoViga, final: bool = False):
    """D-2705 e D-4453: (barra, x) → fração da força com que a barra entra no MRd da `capacidade`, que põe toda barra junto da
    face da seção em x. A barra é reta: onde a viga muda de altura, a de baixo que vem do trecho de fundo mais alto e a de
    cima que vem do trecho de topo mais baixo ficam Δ para dentro, com o braço z − Δ. Como o MRd(r·n) = r·F·(d − 0,4·r·x),
    r = 1 − Δ/(d − 0,8·x) dá no máximo F·(z − Δ) (17.2.2), com x da largura dali e de todas as barras da face que passam ali.
    `final`: as barras já são as do detalhe; antes disso a de cima ainda vai ser cortada no degrau (`degraus_do_topo`) e segue
    o topo de cada trecho. None sem mudança de seção nem desnível: todas inteiras."""
    ent, pv = res.entrada, res.parametros
    if not (ent.desniveis or ent.secoes):
        return None
    # VI.11g7: o mesmo concreto da `capacidade` (αc, λ e x/d do grupo II em 17.2.2 e 14.6.4.3; ηc em 8.2.10.1)
    fyd, conc = pv.fyk / pv.crit.gama_s, fx.concreto(pv.fck, pv.crit)
    sigma = conc.sigma_cd * 10.0                                   # MPa, como o fyd

    def altura_da_barra(b: BarraViga, x: float) -> float:
        """cm, da barra (junto da face dela) à face comprimida em x; na face do apoio, a do vão daquele lado."""
        if any(abs(x - ap.s0) < 1e-6 for ap in ent.apoios):
            x -= 2e-6
        elif any(abs(x - ap.s1) < 1e-6 for ap in ent.apoios):
            x += 2e-6
        if b.face == INFERIOR:
            topo = ent.desnivel(x) if any(a.s0 < x < a.s1 for a in ent.apoios) else ent.faces_efetivas(x)[1]
            return -topo * CM - _nivel_da_barra(b, ent)
        ap = next((a for a in ent.apoios if a.s0 < x < a.s1), None)          # ali o pilar completa o concreto
        fundo = -ent.faces_efetivas(x)[2] * CM if ap is None else min(_fundo_da_viga(ent, ap.s0 - 1e-6), _fundo_da_viga(ent, ap.s1 + 1e-6))
        return _topo_da_barra(b, ent) - fundo

    def mais_estreita(b: BarraViga, caixa: float) -> float:
        """cm, a menor largura por onde a barra passa: reta, ela segue no trecho largo nas camadas do estreito."""
        fins = [s for s, *_r in ent.secoes[1:]] + [ent.s_fim]
        return min([caixa] + [b_ * CM for (s, b_, _h), f in zip(ent.secoes, fins) if min(f, b.s1) - max(s, b.s0) > 0.01])

    def fator(barras: list[BarraViga], b: BarraViga, x: float) -> float:
        if b.face not in (INFERIOR, SUPERIOR):
            return 1.0
        embaixo = b.face == INFERIOR
        caixa, h = secao_no_ponto(ent, x)
        delta = max(0.0, h - altura_da_barra(b, x)) if embaixo or (final and ent.desniveis) else 0.0
        estreita = mais_estreita(b, caixa)
        if delta <= 1e-6 and estreita >= caixa - 1e-6:
            return 1.0
        bw, largura = ent.alma(caixa / CM) * CM, ent.largura_das_barras(caixa / CM, embaixo) * CM
        aqui = [o for o in barras if o.face == b.face and o.s0 - 1e-6 <= x <= o.s1 + 1e-6]
        area = sum(o.qtd * pm.area_barra(o.phi) for o in aqui)
        # várias camadas: o centro das de baixo, com a folga vertical mínima de 2 cm (18.3.2.2) e a camada cheia
        n = sum(o.qtd for o in aqui)
        phi = b.phi / 10.0

        def subida(larg: float) -> float:
            cabem = max(2, int((larg - 2 * pv.cobrimento * CM - 2 * pv.phi_estribo / 10.0 + 2.0) // (phi + 2.0)))
            return sum(k // cabem for k in range(n)) / n * (phi + 2.0) if n else 0.0

        sobe = subida(largura)
        delta += max(0.0, subida(ent.largura_das_barras(estreita / CM, embaixo) * CM) - sobe)
        if delta <= 1e-6:
            return 1.0
        d = h - pv.cobrimento * CM - pv.phi_estribo / 10.0 - b.phi / 20.0 - sobe
        # a área além do limite x/d (14.6.4.3) não entra na `capacidade`: também não conta aqui
        limite = conc.lam * conc.xd_lim * d * sigma * bw / fyd
        braco = d - min(area, limite) * fyd / (sigma * bw)
        return max(0.0, 1.0 - delta / braco) * min(1.0, limite / area) if braco > 0.0 else 0.0
    return fator


def _n_equivalente(barras: list[BarraViga], face: str, x: float, phi_long: float, lb_porta=None,
                   lb_face=None, zonas=(), fator=None) -> float:
    """Barras principais da face em x contadas como barras φ `phi_long` de mesma área (D-726): a `capacidade` é a de n
    barras φ `phi_long`, e a barra de outra bitola (a imposta, ou a menor da troca nos vértices, D-412) entra pela
    área dela, Σ qtd·A(φ) / A(φ_long). Só com barras φ `phi_long` é o n inteiro de `_n_barras`.
    Com `lb_face`, a barra de cima entra pela fração que a ponta reta dela já ancorou em x (D-2745), e a de baixo também
    dentro das `zonas` (D-2704, `_zonas_do_positivo`). `fator`: o da altura da barra no degrau (`_fator_da_altura`)."""
    ancorar = face == INFERIOR and lb_face is not None and any(a <= x <= b for a, b in zonas)
    aqui = [b for b in barras if b.face == face and ((b.mrd_barra > 0 and b.s0 - 1e-6 <= x <= b.s1 + 1e-6)
                                                      or _porta_ancorado(b, x, lb_porta))]   # D-1732
    def qtd(b) -> float:
        return ancorada(b) if fator is None else ancorada(b) * fator(barras, b, x)

    def ancorada(b) -> float:                        # D-1732 e D-2745: cada barra pela fração ancorada
        if b.papel == PORTA:
            return b.qtd * _fracao_porta(b, x, lb_porta)
        if ancorar:
            return b.qtd * _fracao_da_barra(b, x, lb_face, b.gancho_e > 0.0, b.gancho_d > 0.0)
        return b.qtd * _fracao_principal(b, x, lb_face)
    if all(abs(b.phi - phi_long) < 1e-9 for b in aqui) and all(b.papel != PORTA for b in aqui):
        return sum(qtd(b) for b in aqui)
    return sum(qtd(b) * pm.area_barra(b.phi) for b in aqui) / pm.area_barra(phi_long)


def _cap_equivalente(cap_fn, face: str, n: float, outros, x: float | None = None) -> float | None:
    """MRd de n barras equivalentes (D-726, HIPÓTESE CONSERVADORA): n inteiro, o da `capacidade`; n fracionário, a
    interpolação linear entre ⌊n⌋ e ⌊n⌋ + 1 barras. O MRd cresce com a área de forma côncava (o braço de alavanca diminui
    com mais aço), então a reta entre os dois pontos fica abaixo da curva, a favor da segurança. None se ⌊n⌋ + 1 não cabe
    (vale então o MRd de ⌊n⌋)."""
    extra = () if x is None else (x,)                 # VT.1: a posição, para a mesa da seção T
    if 1e-9 < n and hasattr(cap_fn, "finas") and cap_fn(face, 2, outros, *extra) is None:
        return cap_fn.finas(face, n, outros, *extra)  # D-2707: nem 2 barras φ_long valem na seção
    if abs(n - round(n)) < 1e-9:
        return cap_fn(face, int(round(n)), outros, *extra)
    lo = math.floor(n)
    c0, c1 = cap_fn(face, lo, outros, *extra), cap_fn(face, lo + 1, outros, *extra)
    if c0 is None:
        return None
    return c0 if c1 is None else c0 + (n - lo) * (c1 - c0)


def _lb_porta(res: ResultadoViga):
    """D-1732 e D-2745: ℓb (m, 9.4.2.4) da barra (porta-estribo ou principal de cima) pela face: embaixo em boa
    aderência; em cima, pela posição (9.3.1). Onde a viga muda de altura, `lb_m.das_pontas(barra, x)` dá o ℓb de cada
    ponta da barra de cima pela altura dela nas seções entre a ponta e x (D-4453): com trechos de aderência boa e má, o ℓb
    equivalente, em que cada um ancora a parte dele (9.3.1 classifica os trechos da barra; D-4556)."""
    ent, pv = res.entrada, res.parametros
    h, c = ent.h * CM, pv.cobrimento * CM

    def lb_m(phi: float, face: str) -> float:
        y = h - c - phi / 20.0 if face == SUPERIOR else c + phi / 20.0
        return lb_cm(fck_das_barras(ent, pv, face == SUPERIOR), phi, pv.fyk, boa_aderencia(y, h), pv.crit) / CM

    if not (ent.secoes or ent.desniveis):
        return lb_m
    quebras = sorted({s for s, *_r in ent.secoes} | {s for s, _d in ent.desniveis})

    def do_trecho(b: BarraViga, a0: float, a1: float) -> float:
        xs = [a0] + [s for s in quebras if a0 < s < a1] + [a1]
        soma, pior = 0.0, 0.0
        for p, q in zip(xs, xs[1:]):
            if q - p <= 1e-3 and len(xs) > 2:
                continue
            m = 0.5 * (p + q)
            h_ = ent.secao(m)[1] * CM
            y = h_ - c - b.phi / 20.0
            if DEGRAU_DO_TOPO in b.descricao:         # a peça já cortada no degrau: reta, sob o topo mais baixo por onde passa
                y = min(y, _topo_da_barra(b, ent) - c - pv.phi_estribo / 10.0 - b.phi / 20.0 - _fundo_da_viga(ent, m))
            l_b = lb_cm(fck_das_barras(ent, pv, True), b.phi, pv.fyk, boa_aderencia(y, h_), pv.crit) / CM
            soma, pior = soma + (q - p) / l_b, max(pior, l_b)
        return (a1 - a0) / soma if soma > 0.0 else pior

    def das_pontas(b: BarraViga, x: float):
        return (do_trecho(b, b.s0, x), do_trecho(b, x, b.s1)) if b.face == SUPERIOR else lb_m(b.phi, b.face)
    lb_m.das_pontas = das_pontas
    return lb_m


def _com_os_degraus(ent, xs, ys) -> list[tuple[float, float]]:
    """D-4453: a envoltória (xs, ys) com um ponto de cada lado das mudanças de seção ou de topo fora dos apoios, onde o
    concreto que resiste é o menor (14.6.2.3) e que as seções da análise podem pular."""
    pts, degraus = list(zip(xs, ys)), []
    for c in sorted({s for s, *_r in ent.secoes[1:]} | {s for s, _d in ent.desniveis[1:]}):
        if any(ap.s0 - 1e-3 <= c <= ap.s1 + 1e-3 for ap in ent.apoios):
            continue
        degraus += [c - 1e-4, c + 1e-4]
    if degraus:                                       # a seção que abre até a face do apoio também
        degraus += [x for ap in ent.apoios for x in (ap.s0 - 1e-4, ap.s1 + 1e-4)]
    for x in degraus:
        i = next((i for i in range(1, len(pts)) if pts[i - 1][0] < x < pts[i][0]), None)
        if i is not None:
            (x0, y0), (x1, y1) = pts[i - 1], pts[i]
            pts.insert(i, (x, y0 + (y1 - y0) * (x - x0) / (x1 - x0)))
    return pts


def _pouco_concreto_comum(ent, x: float) -> bool:
    """D-4453: fora dos apoios, x junto de um degrau cujo concreto comum é menor que a menor altura da viga."""
    return (bool(ent.desniveis) and not any(a.s0 - 1e-9 <= x <= a.s1 + 1e-9 for a in ent.apoios)
            and ent.secao_efetiva(x)[1] < ent.menor_altura - 1e-3)


def descobertos(barras: list[BarraViga], res: ResultadoViga, par: ParametrosArmacao = ParametrosArmacao(),
                so_sem_barra: bool = False, final: bool = False) -> list:
    """Trechos onde o MRd das barras que passam ali (`capacidade`) não cobre a envoltória decalada do V.5
    (18.3.2.3.1; o «degrau» do TQS), nas duas faces, dentro das pontas das barras: (face, a, b, x, m, cap), com
    [a, b] entre as amostras cobertas vizinhas (a favor da segurança) e (x, m, cap) o ponto de maior falta (cap None:
    as barras que passam ali não cabem na seção). `final`: `_fator_da_altura`. `so_sem_barra`: só onde o MRd é zero e o momento passa do resíduo."""
    dec = res.decalada
    cap_fn = capacidade(res, par)
    lb_face = _lb_porta(res)                          # D-2745: a barra de cima só conta pelo que já ancorou
    lb_porta = lb_face if par.porta_na_capacidade else None                 # D-1732
    ini = res.entrada.s_inicio + res.parametros.cobrimento
    fim = res.entrada.s_fim - res.parametros.cobrimento
    zonas = _zonas_do_positivo(barras, res, par)      # D-2704
    fator = _fator_da_altura(res, final)              # D-2705, D-4453
    saida = []
    for face, ys, sinal in ((INFERIOR, dec.m_max, 1.0), (SUPERIOR, dec.m_min, -1.0)):
        pts = []
        for x, y in _com_os_degraus(res.entrada, dec.x, ys):
            if not ini - 1e-9 <= x <= fim + 1e-9:     # no cobrimento da ponta não há barra (ela termina no gancho)
                continue
            m = sinal * y
            cap = (_cap_equivalente(cap_fn, face, _n_equivalente(barras, face, x, res.parametros.phi_long, lb_porta,
                                                                  lb_face, zonas, fator),
                                    outros_na_face(barras, face, x, lb_porta), x) if m > TOL else 0.0)
            falta = m > TOL and (cap is None or m > cap * (1.0 + 1e-6) + 1e-6)
            if so_sem_barra:
                # D-4453: também no degrau em que o concreto comum é menor que qualquer altura da viga e não resiste ao momento
                falta = m > POSITIVO_NO_APOIO_MINIMO and (cap == 0.0 or (falta and _pouco_concreto_comum(res.entrada, x)))
            pts.append((x, m, cap, falta))
        i = 0
        while i < len(pts):
            if not pts[i][3]:
                i += 1
                continue
            j = i
            while j + 1 < len(pts) and pts[j + 1][3]:
                j += 1
            pior = max(pts[i:j + 1], key=lambda p: p[1] - (p[2] or 0.0))
            saida.append((face, pts[max(i - 1, 0)][0], pts[min(j + 1, len(pts) - 1)][0], pior[0], pior[1], pior[2]))
            i = j + 1
    return saida


def cobertura(barras: list[BarraViga], res: ResultadoViga, par: ParametrosArmacao = ParametrosArmacao(),
              final: bool = False) -> list[str]:
    """Um aviso por trecho que a armação não cobre (`descobertos`): sobra só quando o reforço automático não cabe
    (seção com As′, cujo MRd aqui é só o das tracionadas, ou barras demais para a largura). O momento até
    `POSITIVO_NO_APOIO_MINIMO` é resíduo da análise e não vira aviso (D-2707)."""
    return [f"Armadura {face} insuficiente de s = {_n(a, 2)} a {_n(b, 2)} m: a envoltória decalada chega a "
            f"{_n(m)} kN·m e " + (f"as barras resistem {_n(cap)} kN·m" if cap is not None else
                                  "as barras necessárias não cabem na seção ou passam do limite de ductilidade ou da taxa máxima")
            + " (18.3.2.3.1). Detalhe à mão as barras desse trecho, use outra bitola ou aumente a seção."
            for face, a, b, _, m, cap in descobertos(barras, res, par, final=final) if m > POSITIVO_NO_APOIO_MINIMO]


def sem_barra(barras: list[BarraViga], res: ResultadoViga, par: ParametrosArmacao = ParametrosArmacao()) -> tuple[str, ...]:
    """D-2707: os trechos com momento e nenhuma barra resistindo na face (MRd = 0): a viga não atende. Onde há barra e o
    MRd dela não chega à envoltória fica o aviso da `cobertura`: ali a conferência é a favor da segurança (não conta a
    armadura dupla) e não basta para reprovar. Exceção (D-4453): no degrau com pouco concreto comum a falta parcial reprova."""
    ent = res.entrada
    return tuple(f"momento de {_n(m)} kN·m " + (f"no degrau com {_n(ent.secao_efetiva(x)[1] * CM, 1)} cm de concreto comum, que não resiste a ele, "
                                                if _pouco_concreto_comum(ent, x) else f"sem armadura {face} ") + f"de s = {_n(a, 2)} a {_n(b, 2)} m"
                 for face, a, b, x, m, _cap in descobertos(barras, res, par, so_sem_barra=True))


FOLGA_NO_APOIO = 0.005              # fração da As: o arredondamento das áreas das barras


def falta_no_apoio(barras: list[BarraViga], res: ResultadoViga) -> tuple[str, ...]:
    """Os textos de `_faltas_no_apoio`, para a Central (VIG-14) e o elemento."""
    return tuple(texto for texto, _falta in _faltas_no_apoio(barras, res).values())


def _sem_as(barras: list[BarraViga], res: ResultadoViga) -> dict[str, float]:
    """D-4453: onde as barras de cima não somam a As pedida, e quanto falta (cm²): os lados dos apoios e os negativos do
    vão (D-2707)."""
    lb_face, saida = _lb_porta(res), {r: falta for r, (_texto, falta) in _faltas_no_apoio(barras, res).items()}
    for sf in res.flexao:
        if "(negativo" in sf.rotulo:
            tem = sum(b.qtd * pm.area_barra(b.phi) * _fracao_principal(b, sf.s, lb_face) for b in barras
                      if b.face == SUPERIOR and b.papel == PRINCIPAL and b.s0 - 1e-6 <= sf.s <= b.s1 + 1e-6)
            if tem < sf.resultado.as_adotada * (1.0 - FOLGA_NO_APOIO):
                saida[sf.rotulo] = sf.resultado.as_adotada - tem
    return saida


def _perdeu_as(antes: dict[str, float], agora: dict[str, float]) -> bool:
    """D-4555: algum lado de apoio ou negativo do vão ficou sem a As dele, ou com mais falta do que já tinha (`_sem_as`)."""
    return any(falta > antes.get(rotulo, 0.0) + 1e-6 for rotulo, falta in agora.items())


def _faltas_no_apoio(barras: list[BarraViga], res: ResultadoViga) -> dict[str, tuple[str, float]]:
    """D-4451: {rótulo: (texto, cm² que faltam)} dos lados de apoio em que as barras de cima não somam a As pedida ali (cálculo ou mínima da 17.3.5.2.1), com a
    seção que a viga tem na face (`flexao_faces`). Cada barra conta pela fração já ancorada na face (9.4.2.5); os
    porta-estribos não contam."""
    ent, lb_face, saida = res.entrada, _lb_porta(res), {}
    for sf in res.flexao_faces:
        ap, esq = apoio_do_rotulo(ent, sf), sf.rotulo.endswith("(esq.)")
        if ap is None or not math.isfinite(sf.resultado.as_adotada):
            continue
        x = ap.s0 if esq else ap.s1
        tem = sum(b.qtd * pm.area_barra(b.phi) * _fracao_principal(b, x, lb_face) for b in barras
                  if b.face == SUPERIOR and b.papel == PRINCIPAL and b.s0 - 1e-6 <= x <= b.s1 + 1e-6)
        pede = sf.resultado.as_adotada
        if tem < pede * (1.0 - FOLGA_NO_APOIO):
            sec = sf.resultado.sec
            saida[sf.rotulo] = (f"{ap.nome}, lado {'esquerdo' if esq else 'direito'} ({_n(sec.bw, 0)}/{_n(sec.h, 0)}): "
                                f"{_n(tem)} cm² em cima, pede {_n(pede)} cm²", pede - tem)
    return saida


def _escalonar_negativos(barras: list[BarraViga], res: ResultadoViga, par: ParametrosArmacao, lb, ancoragem_ponta,
                         comprimentos: list, ancoragens: list) -> None:
    """CAL.2 (D-1735): negativo longo escalonado, como o TQS (V114 da OBRA-3: 2 ø20 até o meio do vão e 2 ø16 até o
    P10, onde o Estructo levava 2 ø25 até o P10). Para cada negativo longo (n barras φ), entre as `bitolas_flexao`
    menores que φ: MRd de n barras φf (o menor entre o arranjo real, 17.2.2, e o que a conferência enxerga, D-726);
    a barra grossa fica só no trecho [xa, xb] onde a envoltória decalada (18.3.2.3.1) passa desse MRd; as pontas, n
    barras φf, vão da ponta original da longa até se sobreporem à grossa num traspasse ℓ0t = α0t·ℓb ≥ máx(15φ; 200
    mm) da barra fina (9.5.2.2.1; α0t = 2, todas emendadas na mesma seção; ℓb básico, sem a redução As,calc/As,ef:
    HIPÓTESE CONSERVADORA da D-1735), como as emendas das barras de mais de 12 m. Fora de [xa, xb] as finas sozinhas
    cobrem a decalada; dentro, a grossa. D-2745: a grossa começa antes de xa o que faltar para as barras dali, cada uma
    pela fração já ancorada (9.4.2.5), cobrirem a decalada; e passa ℓb do eixo de cada apoio em que as finas não somam a
    As adotada dele (cálculo ou mínima; o TQS leva essa As inteira ao apoio). Se com isso ela entra no apoio extremo,
    vai até a ponta com o gancho calculado, sem barra fina ali. D-3708: a grossa reta mais curta que o próprio ℓb não sai. No apoio extremo a ponta fina leva o gancho calculado
    para φf (As,calc = As,ef) e só vale se ele ancorar; na ponta livre do balanço, a perna mínima. Escolhe a φf de menor
    massa e só troca quando a massa cai pelo menos `ESCALONAR_KG_MIN`; desfaz se a conferência (`descobertos`) achar trecho de cima sem
    cobertura fora dos que já havia ou se algum lado de apoio ou negativo do vão ficar sem a As dele (`_perdeu_as`, D-4555): uma
    barra conta com a vizinha, que a troca seguinte pode encurtar."""
    ent, pv = res.entrada, res.parametros
    dec = res.decalada
    caixa, h = secao_minima(ent)                      # D-411: a menor seção (a favor da segurança)
    bw = ent.alma(caixa / CM) * CM
    sec, conc, aco = fx.secao(bw, h), fx.concreto(pv.fck, pv.crit), fx.aco(pv.fyk, pv.crit)
    c, phit = pv.cobrimento * CM, pv.phi_estribo
    finas = sorted(x for x in par.bitolas_flexao if any(abs(x - y) < 1e-9 for y in par.bitolas))
    cap_fn = capacidade(res, par)
    lb_face = _lb_porta(res)
    flex = {s.rotulo: s for s in res.flexao}
    # D-2745: As adotada (cm²) do negativo de cada apoio
    as_apoio = {ap.nome: flex[f"Apoio {ap.nome}"].resultado.as_adotada for ap in ent.apoios
                if f"Apoio {ap.nome}" in flex}

    # D-2707: e a do negativo de cada trecho do vão
    as_vao = [(s.s, s.resultado.as_adotada) for s in res.flexao if "(negativo" in s.rotulo]

    def apoios_sem_as(b: BarraViga, phi_f: float) -> list:
        """D-2745: posições sob a longa (eixo do apoio ou, D-2707, pico do negativo do vão) em que n barras φf, com as
        outras principais de cima dali, não somam a As adotada."""
        saida = []
        for ap in ent.apoios:
            x = min(max((ap.s0 + ap.s1) / 2, b.s0), b.s1)
            if ap.nome in as_apoio and ap.s0 - 1e-6 <= x <= ap.s1 + 1e-6:
                saida.append((x, (ap.s0 + ap.s1) / 2, as_apoio[ap.nome]))
        saida += [(x, x, as_) for x, as_ in as_vao if b.s0 - 1e-6 <= x <= b.s1 + 1e-6]
        faltam = []
        for x, eixo, as_ in saida:
            outras = sum(o.qtd * _fracao_principal(o, x, lb_face) * pm.area_barra(o.phi) for o in barras
                         if o is not b and o.face == SUPERIOR and o.papel == PRINCIPAL
                         and o.s0 - 1e-6 <= x <= o.s1 + 1e-6)
            if outras + b.qtd * pm.area_barra(phi_f) < as_ - 0.005:
                faltam.append(eixo)
        return faltam

    def comeco_da_grossa(b: BarraViga, phi_f: float, x_t: float, l0: float, lado: int) -> float:
        """D-2745: ponta da grossa do lado `lado` (0 = esquerda), de x_t para fora, de 5 em 5 cm até o ℓb dela, até a
        fina (que acaba a ℓ0t para dentro de x_t), a grossa e as outras barras de cima dali, cada uma pela fração
        ancorada, cobrirem a decalada no trecho da emenda."""
        dentro = 1.0 if lado == 0 else -1.0
        lb_g, lb_f = lb_face(b.phi, SUPERIOR), lb_face(phi_f, SUPERIOR)
        ag, af = (b.qtd * pm.area_barra(z) / pm.area_barra(pv.phi_long) for z in (b.phi, phi_f))
        outras = [o for o in barras if o is not b]
        pts = [((x - x_t) * dentro, -m, _n_equivalente(outras, SUPERIOR, x, pv.phi_long, None, lb_face))
               for x, m in zip(dec.x, dec.m_min) if m < -TOL and -1e-9 <= (x - x_t) * dentro <= max(l0, lb_g)]
        # longe da outra ponta: só o lado desta emenda limita a tensão
        longe = 1e3
        g = BarraViga(SUPERIOR, 1, b.phi, 0.0, longe, 0.0, 1.0, "")
        f = BarraViga(SUPERIOR, 1, phi_f, -longe, l0, 1.0, 0.0, "")
        recuo = 0.0
        while recuo < lb_g - 1e-9:
            if all(m <= (_cap_equivalente(cap_fn, SUPERIOR,
                                          n_o + ag * _fracao_reta(replace(g, s0=-recuo), u, lb_g, False, True)
                                          + (af * _fracao_reta(f, u, lb_f, True, False) if u <= l0 + 1e-9 else 0.0),
                                          (0, 0.0)) or 0.0) * (1.0 + 1e-6) + 1e-6 for u, m, n_o in pts):
                break
            recuo = min(recuo + 0.05, lb_g)
        return x_t - dentro * recuo

    def ate_a_ponta(b: BarraViga, g0: float, g1: float) -> tuple[float, float]:
        """D-2745: dentro do apoio extremo (ou a menos de 10 cm da ponta) a grossa segue até a ponta, com o gancho que a longa tinha."""
        if g0 < max([b.s0 + 0.10] + [ap.s1 for ap in ent.apoios if ap.s0 <= b.s0 <= ap.s1]):
            g0 = b.s0
        if g1 > min([b.s1 - 0.10] + [ap.s0 for ap in ent.apoios if ap.s0 <= b.s1 <= ap.s1]):
            g1 = b.s1
        return g0, g1

    def mrd_n(n: int, phi_: float) -> float | None:
        try:
            arr = dt.arranjar(n, phi_, ent.largura_das_barras(caixa / CM, False) * CM, c, phit, par.brita, par.vibrador_na(SUPERIOR))
        except dt.ErroDetalhamento:
            return None
        return fx.verificar(sec, _camadas(arr, h), conc, aco, positivo=False, crit=pv.crit).mrd / CM

    def kg(b: BarraViga) -> float:
        return b.qtd * b.comprimento / CM * ferros.massa_linear(b.phi)

    def faltas() -> list:
        return [(a, b_) for f, a, b_, *_ in descobertos(barras, res, par) if f == SUPERIOR]

    def piorou(antes_: list) -> bool:
        """Algum trecho de cima sem cobertura fora dos que já havia antes (que o reforço já trata)."""
        return any(not any(a0 - 1e-6 <= a and b_ <= b0 + 1e-6 for a0, b0 in antes_) for a, b_ in faltas())

    antes = None
    for b in list(barras):
        if b.face != SUPERIOR or b.papel != PRINCIPAL or not b.descricao.endswith("(longo)"):
            continue
        base = b.descricao[: -len("(longo)")].rstrip()
        opcoes = []
        for phi_f in (x for x in finas if x < b.phi - 1e-9 and not par.fina_demais(x, b.qtd)):     # D-1825
            # MRd de n barras φf: o do arranjo real e o que a conferência (`descobertos`, D-726) enxerga, o menor
            cap = mrd_n(b.qtd, phi_f)
            cap_c = _cap_equivalente(cap_fn, SUPERIOR, b.qtd * pm.area_barra(phi_f) / pm.area_barra(pv.phi_long),
                                     (0, 0.0))
            if cap is None or cap_c is None:
                continue
            cap = min(cap, cap_c)
            fora = [x for x, m in zip(dec.x, dec.m_min) if b.s0 - 1e-9 <= x <= b.s1 + 1e-9 and -m > cap + TOL]
            if not fora:                              # n barras φf cobrem o trecho inteiro: fica a peça original
                continue
            sem_as = apoios_sem_as(b, phi_f)      # abscissas
            xa, xb = min(fora), max(fora)
            # traspasse ℓ0t = α0t·ℓb,nec ≥ máx(15φ; 200 mm) da barra fina (9.5.2.2.1), como as emendas de 12 m
            l0 = _para_cima_5(max(ALFA_0T_TODAS * lb(phi_f, True), 15.0 * phi_f / 1000.0, 0.20) * CM) / CM
            lb_g = lb_face(b.phi, SUPERIOR)
            g0 = min([comeco_da_grossa(b, phi_f, xa, l0, 0)] + [x - lb_g for x in sem_as])
            g1 = max([comeco_da_grossa(b, phi_f, xb, l0, 1)] + [x + lb_g for x in sem_as])
            g0, g1 = ate_a_ponta(b, g0, g1)
            com_gancho = (g0 <= b.s0 + 1e-6 and b.gancho_e) or (g1 >= b.s1 - 1e-6 and b.gancho_d)
            curta = g1 - g0 < lb_g - 1e-6 and not com_gancho
            if curta:                                 # D-3708: não chega ao próprio ℓb e não trabalha; ℓb para cada lado do trecho
                g0, g1 = ate_a_ponta(b, xa - lb_g, xb + lb_g)
            pecas = [replace(b, s0=g0, s1=g1, gancho_e=b.gancho_e if g0 <= b.s0 + 1e-6 else 0.0,
                             gancho_d=b.gancho_d if g1 >= b.s1 - 1e-6 else 0.0)]
            ancs, ok = [], True
            for lado, corta in ((0, g0 > b.s0 + 1e-6), (1, g1 < b.s1 - 1e-6)):
                if not corta:
                    continue
                perna, a = ancoragem_ponta(lado, b.qtd, phi_f) if (b.gancho_e, b.gancho_d)[lado] > 0 else (0.0, None)
                if a is not None:
                    if not a.ok:                      # o gancho da bitola fina não ancora no apoio extremo
                        ok = False
                        break
                    ancs.append((lado, a))
                if lado == 0:
                    pecas.append(BarraViga(SUPERIOR, b.qtd, phi_f, b.s0, min(xa + l0, b.s1), perna, 0.0,
                                           f"{base}, ponta esquerda (longo)", cap / b.qtd, PRINCIPAL))
                else:
                    pecas.append(BarraViga(SUPERIOR, b.qtd, phi_f, max(xb - l0, b.s0), b.s1, 0.0, perna,
                                           f"{base}, ponta direita (longo)", cap / b.qtd, PRINCIPAL))
            if not ok:
                continue
            if len(pecas) == 1:
                continue
            if curta and not (b.gancho_e or b.gancho_d):      # D-3708: as vizinhas já cobrem o trecho; antes de tudo, as finas sozinhas, de ponta a ponta
                inteira = replace(b, phi=phi_f, mrd_barra=cap / b.qtd)
                opcoes.append((kg(inteira), phi_f, [inteira], cap, xa, xb, [], l0))
            opcoes.append((sum(kg(p) for p in pecas), phi_f, pecas, cap, xa, xb, ancs, l0))
        # D-2745: da mais leve para a mais pesada; a que descobre trecho novo se desfaz e entra a seguinte
        opcoes = sorted((o for o in opcoes if kg(b) - o[0] >= ESCALONAR_KG_MIN), key=lambda o: o[0])
        if opcoes and antes is None:
            antes = faltas()
        antes_as = _sem_as(barras, res) if opcoes else {}
        k = barras.index(b)
        for _massa, phi_f, pecas, cap, xa, xb, ancs, l0 in opcoes:
            barras[k:k + 1] = pecas
            if not piorou(antes) and not _perdeu_as(antes_as, _sem_as(barras, res)):       # D-4555
                break
            barras[k:k + len(pecas)] = [b]
        else:
            continue
        # a ancoragem da bitola grossa no apoio extremo dá lugar à da fina
        for _lado, a in ancs:
            velho = a.rotulo.replace(f"Ø{_b(phi_f)}", f"Ø{_b(b.phi)}", 1)
            ancoragens[:] = [x for x in ancoragens if x.rotulo != velho]
            ancoragens.append(a)
        if len(pecas) == 1:
            comprimentos.append((f"{b.qtd} Ø{_b(phi_f)} superior, {base}", f"s = {_n(b.s0, 3)} a {_n(b.s1, 3)} m",
                                 f"no lugar de {b.qtd} Ø{_b(b.phi)}: |Md| decalado > {_n(cap)} kN·m só de {_n(xa, 3)} a {_n(xb, 3)} m, coberto com as barras "
                                 "vizinhas (D-3708)"))
            continue
        comprimentos.append((f"{b.qtd} Ø{_b(b.phi)} superior, {base} (escalonado)",
                             f"s = {_n(pecas[0].s0, 3)} a {_n(pecas[0].s1, 3)} m; pontas {b.qtd} Ø{_b(phi_f)}",
                             f"|Md| decalado > {_n(cap)} kN·m (MRd de {b.qtd} Ø{_b(phi_f)}) de {_n(xa, 3)} a "
                             f"{_n(xb, 3)} m; pontas com traspasse ℓ0t = {_n(l0 * CM, 0)} cm (9.5.2.2.1, D-1735)"))
    _juntar_longos(barras, comprimentos, res, par)


def _tirar_negativo_repetido(barras: list[BarraViga], nova: BarraViga, apoios: list[str], comprimentos: list, ancoragens: list) -> None:
    """D-4453 (V142 da OBRA-2, na V101): o negativo do vão na mesma zona de Md < 0 do apoio cobre o dele. Saem as barras do
    apoio que ficam inteiras dentro da `nova`, se ela tem a área e o MRd delas somados."""
    for nome in apoios:
        dele = [b for b in barras if b is not nova and b.face == SUPERIOR and b.papel == PRINCIPAL
                and b.descricao in (f"negativo de {nome} (longo)", f"negativo de {nome} (curto)")]
        if not dele or any(b.s0 < nova.s0 - 1e-6 or b.s1 > nova.s1 + 1e-6 for b in dele) \
                or sum(b.qtd * pm.area_barra(b.phi) for b in dele) > nova.qtd * pm.area_barra(nova.phi) + 1e-9 \
                or sum(b.qtd * b.mrd_barra for b in dele) > nova.qtd * nova.mrd_barra + 1e-9:
            continue
        barras[:] = [b for b in barras if not any(b is x for x in dele)]
        for b in dele:
            ancoragens[:] = [a for a in ancoragens if a.rotulo != f"{b.qtd} Ø{_b(b.phi)} (superior) em {nome}"]
            comprimentos.append((f"{b.qtd} Ø{_b(b.phi)} superior, {b.descricao}", f"coberto por: {nova.descricao}",
                                 "mesma zona de Md < 0 (D-4453)"))


def _porta_como_reforco(barras: list[BarraViga], face: str, a: float, b: float, xp: float, mp: float,
                        area_reforco: float, na_esq: bool, na_dir: bool, ini: float, fim: float, apoios, pv, h: float,
                        c: float, crit, topo: bool, fbd_boa, cap_fn, phi_long: float, lb_porta, ancoragens: list,
                        comprimentos: list, avisos: list, fator=None, fck: float = 0.0) -> bool:
    """CAL.3 (D-1736, calibração do detalhamento contra o TQS, 11/12/2026; V101 N5 da OBRA-2): o reforço do trecho
    descoberto [a, b] que chegaria à ponta da viga (`na_esq`/`na_dir`) sai e o porta-estribo da face que passa por
    todo o trecho, chega à mesma ponta e tem área ≥ a do reforço ganha ali o gancho do reforço: calculado no apoio
    extremo (9.4.2.5, As,calc = As,ef, como o reforço, a favor da segurança) ou a perna mínima na ponta livre; a ponta
    fica ancorada e o porta-estribo conta inteiro no MRd (`_fracao_porta`). Só se a capacidade em `xp` passar a cobrir
    `mp`; senão nada muda e fica o reforço. Devolve se trocou."""
    if not (na_esq or na_dir):
        return False
    for i, p in enumerate(barras):
        if (p.face != face or p.papel != PORTA or p.s0 > a + 1e-6 or p.s1 < b - 1e-6
                or p.qtd * pm.area_barra(p.phi) < area_reforco - 1e-9
                or (na_esq and p.s0 > ini + 1e-6) or (na_dir and p.s1 < fim - 1e-6)):
            continue
        novo, notas = p, []
        for lado, chega in ((0, na_esq), (1, na_dir)):
            if not chega:
                continue
            apoio = apoios[0] if lado == 0 else apoios[-1]
            no_apoio = (apoio.s0 <= ini + 1e-6) if lado == 0 else (apoio.s1 >= fim - 1e-6)
            area = p.qtd * pm.area_barra(p.phi)
            if no_apoio:
                an = ancoragem(f"{p.qtd} Ø{_b(p.phi)} ({face}, porta-estribos ancorado) em {apoio.nome}", fck or pv.fck,
                               p.phi, pv.fyk, fbd_boa(p.phi, topo), area, area, apoio.largura * CM - c, h - 2 * c, crit)
                if not an.ok:
                    return False                      # o gancho não ancora: fica o reforço (e o aviso dele)
                notas.append(an)
                g = min(an.perna, h - 2 * c)
            else:
                g = perna_minima(p.phi, pv.fyk)
            novo = (replace(novo, gancho_e=max(novo.gancho_e, g), ancorada_e=True) if lado == 0 else
                    replace(novo, gancho_d=max(novo.gancho_d, g), ancorada_d=True))
        barras[i] = novo
        n_ex = _n_equivalente(barras, face, xp, phi_long, lb_porta, lb_porta, fator=fator)
        mr = _cap_equivalente(cap_fn, face, n_ex, outros_na_face(barras, face, xp, lb_porta), xp)
        if mr is None or mr < mp * (1 + 1e-9):
            barras[i] = p                             # não cobre: desfaz
            continue
        ancoragens.extend(notas)
        comprimentos.append((f"{p.qtd} Ø{_b(p.phi)} porta-estribos {face}", f"s = {_n(novo.s0, 3)} a {_n(novo.s1, 3)} m",
                             f"ancorado na ponta no lugar do reforço (D-1736): decalada {_n(mp)} kN·m de {_n(a, 3)} a "
                             f"{_n(b, 3)} m; MRd {_n(mr)} kN·m"))
        return True
    return False


def _juntar_porta(barras: list[BarraViga], comprimentos: list) -> None:
    """CAL.3 (D-1737): porta-estribo sobreposto a um negativo longo (em cima) ou a um positivo que vai aos apoios
    (embaixo) de mesma quantidade e bitola vira uma barra só com ele, da ponta mais à esquerda à mais à direita (sem o
    traspasse). Depois dos reforços: a barra junta é a principal e só soma capacidade onde o porta-estribo já estava."""
    def principal(q: BarraViga) -> bool:
        return q.papel == PRINCIPAL and (q.descricao.endswith("(longo)") if q.face == SUPERIOR else
                                         q.face == INFERIOR and "(até os apoios)" in q.descricao)
    recusados: set = set()
    while True:
        par_ = next(((p, q) for p in barras if p.papel == PORTA and p.face in (SUPERIOR, INFERIOR)
                     for q in barras if principal(q) and q.face == p.face and q.qtd == p.qtd
                     and abs(q.phi - p.phi) < 1e-9 and p.s0 <= q.s1 + 1e-6 and q.s0 <= p.s1 + 1e-6
                     and (id(p), id(q)) not in recusados), None)
        if par_ is None:
            return
        p, q = par_
        esq = p if p.s0 < q.s0 - 1e-9 else q
        dir_ = p if p.s1 > q.s1 + 1e-9 else q
        fim_ = " (longo)" if q.descricao.endswith("(longo)") else ""
        base = q.descricao[: -len(fim_)].rstrip() if fim_ else q.descricao
        junta = replace(q, s0=esq.s0, s1=dir_.s1, gancho_e=esq.gancho_e, gancho_d=dir_.gancho_d,
                        descricao=f"{base} + porta-estribos{fim_}")
        if junta.comprimento > COMPRIMENTO_MAXIMO_CM:  # passaria de 12 m: fica o traspasse que já havia
            recusados.add((id(p), id(q)))
            continue
        barras[barras.index(q)] = junta
        barras.remove(p)
        comprimentos.append((f"{junta.qtd} Ø{_b(junta.phi)} {junta.face} (juntas)",
                             f"s = {_n(junta.s0, 3)} a {_n(junta.s1, 3)} m",
                             "porta-estribos e barra principal iguais sobrepostos numa só (D-1737)"))


def _juntar_longos(barras: list[BarraViga], comprimentos: list, res: ResultadoViga | None = None,
                   par: ParametrosArmacao | None = None, ate_12m: bool = False) -> None:
    """D-1735 (pedido do Eng. Rodrigo, 11/12/2026, V315 da OBRA-3: 2 ø10 de cada lado do P6 sobrepostos): negativos
    longos de cima com a mesma quantidade e bitola que se sobrepõem viram uma barra só, da ponta mais à esquerda à mais à
    direita. Na sobreposição ficam metade das barras: com `res`, só junta se a conferência (`descobertos`) não achar
    trecho de cima sem cobertura fora dos que já havia, nem apoio ou negativo do vão sem a As dele, que pode ser a mínima
    (D-4453). MRd por barra: o menor dos dois."""
    def faltas() -> list:
        return [] if res is None else [(a, b_) for f, a, b_, *_ in descobertos(barras, res, par) if f == SUPERIOR]

    def sem_as() -> dict:
        return {} if res is None else _sem_as(barras, res)
    antes, antes_as = faltas(), sem_as()
    recusados: set = set()
    while True:
        longos = [b for b in barras if b.face == SUPERIOR and b.papel == PRINCIPAL and b.descricao.endswith("(longo)")]
        par_ = next(((a, b) for i, a in enumerate(longos) for b in longos[i + 1:]
                     if a.qtd == b.qtd and abs(a.phi - b.phi) < 1e-9 and a.s0 <= b.s1 + 1e-6 and b.s0 <= a.s1 + 1e-6
                     and (id(a), id(b)) not in recusados), None)
        if par_ is None:
            return
        a, b = par_
        esq, dir_ = (a, b) if a.s0 <= b.s0 else (b, a)
        fim_ = a if a.s1 >= b.s1 else b
        base = esq.descricao[: -len("(longo)")].rstrip()
        junta = replace(esq, s0=esq.s0, s1=fim_.s1, gancho_d=fim_.gancho_d, mrd_barra=min(a.mrd_barra, b.mrd_barra),
                        descricao=f"{base} + {dir_.descricao}")
        if ate_12m and junta.comprimento > COMPRIMENTO_MAXIMO_CM:     # CAL.3: fica o traspasse que já havia
            recusados.add((id(a), id(b)))
            continue
        k = barras.index(esq)
        barras[k] = junta
        barras.remove(dir_)
        if any(not any(a0 - 1e-6 <= x0 and x1 <= b0 + 1e-6 for a0, b0 in antes) for x0, x1 in faltas()) or _perdeu_as(antes_as, sem_as()):
            barras.remove(junta)                      # a sobreposição era necessária: desfaz
            barras.insert(k, esq)
            barras.insert(barras.index(esq) + 1, dir_)
            recusados.add((id(a), id(b)))
            continue
        comprimentos.append((f"{junta.qtd} Ø{_b(junta.phi)} superior (juntas)", f"s = {_n(junta.s0, 3)} a "
                             f"{_n(junta.s1, 3)} m", "barras iguais sobrepostas numa só (D-1735)"))


def _juntar_positivos(barras: list[BarraViga], vaos, por_vao: dict, ent, comprimentos: list,
                      emenda=None) -> tuple[list[BarraViga], set]:
    """CAL.7 (D-1828): positivos «até os apoios» de vãos vizinhos (`por_vao`: índice do vão → barra), de mesma
    quantidade e bitola, viram uma barra só, da ponta da primeira à da última, com os ganchos das pontas, enquanto
    couber em `COMPRIMENTO_MAXIMO_CM` (sem emenda nova: a cadeia para antes). Só atravessa o apoio interno com a mesma
    largura e o mesmo fundo dos dois lados (desnível do topo + altura; senão a barra não seria reta). A barra contínua
    cobre tudo o que as duas cobriam (18.3.2.4 c pede só 10φ além da face; continuar é a favor); MRd por barra, o menor.
    Esquerda para a direita, gulosa: o menor número de peças numa cadeia de vãos. O porta-estribo de um vão sem
    positivo (papel PORTA) de mesma quantidade e bitola entra na cadeia como o positivo (V12 da OBRA-2: o vão curto até a
    V43 fica dentro da barra corrida, como o N3 do TQS); a cadeia precisa de ao menos um positivo e o MRd por barra é
    o dos positivos.

    CAL.8 (D-1829): `emenda(esq, dir_, apoio)` (ou None) recebe as duas barras vizinhas onde a cadeia parte só por
    passar de 12 m (mesma quantidade, bitola, largura e fundo dos dois lados do apoio) e devolve as duas emendadas sobre
    esse apoio (18.3.2.4, último parágrafo: com possibilidade de momento positivo no apoio, as barras são contínuas ou
    emendadas sobre ele), ou None para deixá-las como estavam.

    Devolve as peças que ficaram (as juntas e os positivos sozinhos, já emendados) e os apoios emendados, para a
    CAL.9 (D-2000, `_juntar_parte_positivos`)."""
    def fundo(s: float) -> tuple[float, float]:
        b_, h_ = ent.secao(s)
        return round(b_, 4), round(ent.desnivel(s) + h_, 4)

    cadeia: list = []                                  # [(vão, barra)] da barra que está sendo juntada
    partidas: list = []                                # CAL.8: [(barra da esquerda, primeira da direita, apoio)]
    pecas: list = []                                   # CAL.9: o que cada cadeia virou

    def fechar():
        """A barra que a cadeia vira (a junta, ou a própria barra de uma cadeia de um vão), ou None."""
        principais = [b for _v, b in cadeia if b.papel == PRINCIPAL]
        if len(cadeia) < 2 or not principais:
            return cadeia[-1][1] if len(cadeia) == 1 else None
        (v0, b0), (v1, b1) = cadeia[0], cadeia[-1]
        junta = replace(principais[0], s0=b0.s0, s1=b1.s1, gancho_e=b0.gancho_e, gancho_d=b1.gancho_d,
                        mrd_barra=min(b.mrd_barra for b in principais),
                        descricao=f"positivo dos vãos {v0.indice} a {v1.indice} (até os apoios)")
        k = barras.index(b0)
        for _v, b in cadeia:
            barras.remove(b)
        barras.insert(k, junta)
        comprimentos.append((f"{junta.qtd} Ø{_b(junta.phi)} inferior, vãos {v0.indice} a {v1.indice} (juntas)",
                             f"s = {_n(junta.s0, 3)} a {_n(junta.s1, 3)} m",
                             "positivos iguais corridos pelos apoios internos, até 12 m (D-1828)"))
        return junta

    for v in sorted((v for v in vaos if not v.balanco), key=lambda v: v.s0):
        b = por_vao.get(v.indice)
        partiu = None
        if cadeia and b is not None:
            v_ant, b_ant = cadeia[-1]
            ap = v.apoio_esq
            teste = replace(cadeia[0][1], s1=b.s1, gancho_d=b.gancho_d)
            if ap is not None and v_ant.apoio_dir is ap and (b.qtd, b.phi) == (b_ant.qtd, b_ant.phi) \
                    and fundo(ap.s0 - 1e-4) == fundo(ap.s1 + 1e-4):
                if teste.comprimento <= COMPRIMENTO_MAXIMO_CM:
                    cadeia.append((v, b))
                    continue
                partiu = ap                           # só os 12 m separam as duas barras: emenda no apoio (D-1829)
        fechada = fechar()
        if fechada is not None:
            pecas.append(fechada)
        if partiu is not None and fechada is not None:
            partidas.append((fechada, b, partiu))
        cadeia = [(v, b)] if b is not None else []
    fechada = fechar()
    if fechada is not None:
        pecas.append(fechada)
    emendados: set = set()
    if emenda is None:
        return pecas, emendados
    trocas: dict[int, BarraViga] = {}                  # id da barra original → a emendada (a da direita é a primeira
    for esq, dir_, ap in partidas:                     # de uma cadeia que pode ter virado junta)
        esq = trocas.get(id(esq), esq)
        dir_ = next((x for x in barras if x.face == dir_.face and abs(x.s0 - dir_.s0) < 1e-9
                     and (x.qtd, x.phi) == (dir_.qtd, dir_.phi) and x.papel == PRINCIPAL), None)
        if dir_ is None or esq not in barras or esq.papel != PRINCIPAL:
            continue
        par_ = emenda(esq, dir_, ap)
        if par_ is None:
            continue
        a, b = par_
        barras[barras.index(esq)] = a
        barras[barras.index(dir_)] = b
        trocas[id(dir_)] = b
        trocas[id(esq)] = a
        emendados.add(id(ap))
        pecas = [a if x is esq else b if x is dir_ else x for x in pecas]
    return pecas, emendados


def _pontas_positivos_apoios(barras: list[BarraViga], apoios, ini: float, fim: float, modo: str, traspasse,
                             md_positivo, comprimentos: list, avisos: list, degraus=()) -> None:
    """CAL.10 (D-2001): nos apoios internos onde nenhuma barra de baixo atravessa (nenhuma passa 60 cm além das duas
    faces), as barras de baixo que chegam ao apoio (positivo «até os apoios», porta-estribo, raiz do balanço; não o
    cortado nem a As′) vão além da face:
    - `POSITIVO_30PHI`: 30φ além da face de chegada (o que o TQS faz);
    - `POSITIVO_EMENDA`: se o apoio é pilar (vento e recalques podem dar momento positivo no apoio) ou se a decalada tem
      Md > 0 nele, até o eixo + ℓ0t/2 (`traspasse`), de modo que as barras dos dois lados se sobreponham ℓ0t centrado no
      eixo (18.3.2.4.1, último parágrafo: «contínuas ou emendadas sobre o apoio»; 9.5.2.2.1). Sobre viga sem Md > 0,
      fica o 10φ; com só porta-estribos dos dois lados (nenhuma As do vão chega ao apoio), também.
    Nunca encurta; se a barra passaria de 12 m, fica como estava, com aviso. `degraus` ((apoio, funda à esquerda?,
    cobrimento), ...): com o fundo em degrau, a barra do lado mais fundo para no cobrimento da face oposta e a emenda
    anda o que faltar para o lado dela (D-2705)."""
    def chega(b: BarraViga) -> bool:
        return b.face == INFERIOR and b.papel in (PRINCIPAL, PORTA) and "cortado" not in b.descricao
    for ap in apoios:
        if ap.s0 <= ini + 1e-6 or ap.s1 >= fim - 1e-6:
            continue                                  # apoio extremo
        inf = [b for b in barras if chega(b)]
        if any(b.s0 < ap.s0 - 0.6 and b.s1 > ap.s1 + 0.6 for b in inf):
            continue                                  # há barra corrida pelo apoio (D-1828/D-2000)
        esq = [b for b in inf if b.s0 < ap.s0 - 1e-6 and ap.s0 - 1e-6 <= b.s1 <= ap.s1 + 0.6]
        dir_ = [b for b in inf if b.s1 > ap.s1 + 1e-6 and ap.s0 - 0.6 <= b.s0 <= ap.s1 + 1e-6]
        ambos = {id(b) for b in esq} & {id(b) for b in dir_}          # já cruza o apoio (balanço curto): fica
        esq, dir_ = [b for b in esq if id(b) not in ambos], [b for b in dir_ if id(b) not in ambos]
        if not esq or not dir_:
            continue
        md = md_positivo(ap)
        if modo == POSITIVO_EMENDA and ap.tipo != PILAR and md <= 1e-6:
            continue                                  # sobre viga, sem momento positivo: 10φ (18.3.2.4.1)
        if modo == POSITIVO_EMENDA and not any(b.papel == PRINCIPAL for b in esq + dir_):
            continue                                  # só porta-estribos dos dois lados: não há As do vão a emendar
        for lado, grupo in ((0, esq), (1, dir_)):
            for b in grupo:
                if modo == POSITIVO_30PHI:
                    alvo = ap.s0 + 0.030 * b.phi if lado == 0 else ap.s1 - 0.030 * b.phi
                    por = "30φ além da face (D-2001)"
                else:
                    l0, md_t = traspasse(b.phi, b.mrd_barra, b.qtd, ap)
                    anda = next(((-1.0 if funda_esq else 1.0) * max(0.0, l0 / 2 - ap.largura / 2 + c_)
                                 for g, funda_esq, c_ in degraus if g is ap), 0.0)               # D-2705
                    alvo = anda + (ap.centro + l0 / 2 if lado == 0 else ap.centro - l0 / 2)
                    por = (f"emenda sobre {'o pilar' if ap.tipo == PILAR else 'o apoio'}: traspasse ℓ0t = "
                           f"{_n(l0 * CM, 0)} cm centrado no eixo (α0t = 2; Md = {_n(md_t)} kN·m; 9.5.2.2.1, "
                           "18.3.2.4.1; D-2001)")
                novo = replace(b, s1=round(max(b.s1, min(alvo, fim)), 4)) if lado == 0 \
                    else replace(b, s0=round(min(b.s0, max(alvo, ini)), 4))
                if abs(novo.s0 - b.s0) < 1e-6 and abs(novo.s1 - b.s1) < 1e-6:
                    continue
                if novo.comprimento > COMPRIMENTO_MAXIMO_CM:
                    avisos.append(f"{b.qtd} Ø{_b(b.phi)} inferior em {ap.nome}: a ponta pedida passaria de "
                                  f"{COMPRIMENTO_MAXIMO_CM} cm; ficou 10φ além da face (D-2001).")
                    continue
                barras[next(i for i, x in enumerate(barras) if x is b)] = novo
                comprimentos.append((f"{b.qtd} Ø{_b(b.phi)} inferior em {ap.nome}",
                                     f"s = {_n(novo.s0, 3)} a {_n(novo.s1, 3)} m", por))


def _juntar_parte_positivos(barras: list[BarraViga], vaos, pecas: list[BarraViga], emendados: set, ent,
                            comprimentos: list) -> None:
    """CAL.9 (D-2000): onde dois vãos vizinhos têm positivos «até os apoios» da mesma bitola e quantidades diferentes
    (as peças `pecas` que a CAL.7 deixou, já juntas onde eram iguais), as n = menor quantidade correm numa barra só pelo
    apoio interno, e as que sobram na peça maior ficam como estavam (10φ além da face, 18.3.2.4 c; ganchos e MRd por
    barra de antes). V118 da OBRA-3 R02: 4 ø10 num vão e 2 ø10 no outro; o TQS corre 2 ø10 pelo apoio. As condições são
    as da D-1828: mesmo apoio entre os vãos, mesma largura e mesmo fundo dos dois lados, a barra junta até 12 m, ao menos
    uma das peças é positivo (papel PRINCIPAL) e o apoio não teve emenda da D-1829. Cada barra que vai ao apoio continua
    indo (a junta passa por ele): a quantidade que chega a cada apoio e as ancoragens das pontas extremas não mudam.
    Esquerda para a direita; a barra junta segue como a peça da esquerda no apoio seguinte."""
    def fundo(s: float) -> tuple[float, float]:
        b_, h_ = ent.secao(s)
        return round(b_, 4), round(ent.desnivel(s) + h_, 4)

    def cobre(b: BarraViga, v) -> bool:
        meio = (v.s0 + v.s1) / 2
        return b.s0 < meio < b.s1

    vs = sorted((v for v in vaos if not v.balanco), key=lambda v: v.s0)
    for va, vb in zip(vs, vs[1:]):
        ap = va.apoio_dir
        if ap is None or vb.apoio_esq is not ap or id(ap) in emendados:
            continue
        esq = next((b for b in pecas if b in barras and cobre(b, va) and not cobre(b, vb)), None)
        dir_ = next((b for b in pecas if b in barras and cobre(b, vb) and not cobre(b, va)), None)
        if esq is None or dir_ is None or esq.phi != dir_.phi or esq.qtd == dir_.qtd:
            continue
        principais = [b for b in (esq, dir_) if b.papel == PRINCIPAL]
        if not principais or fundo(ap.s0 - 1e-4) != fundo(ap.s1 + 1e-4):
            continue
        n = min(esq.qtd, dir_.qtd)
        junta = replace(min(principais, key=lambda b: b.mrd_barra), qtd=n, s0=esq.s0, s1=dir_.s1,
                        gancho_e=esq.gancho_e, gancho_d=dir_.gancho_d, ancorada_e=esq.ancorada_e,
                        ancorada_d=dir_.ancorada_d, mrd_barra=min(b.mrd_barra for b in principais),
                        descricao=f"positivo dos vãos {va.indice} e {vb.indice} (parte corrida pelo {ap.nome})")
        if junta.comprimento > COMPRIMENTO_MAXIMO_CM:
            continue
        maior, menor = (esq, dir_) if esq.qtd > dir_.qtd else (dir_, esq)
        resto = replace(maior, qtd=maior.qtd - n)
        k = barras.index(esq)
        barras[barras.index(maior)] = resto
        barras.remove(menor)
        barras.insert(min(k, len(barras)), junta)
        pecas[:] = [junta if x is esq or x is dir_ else x for x in pecas]
        comprimentos.append((f"{n} Ø{_b(junta.phi)} inferior, vãos {va.indice} e {vb.indice} (parte corrida)",
                             f"s = {_n(junta.s0, 3)} a {_n(junta.s1, 3)} m",
                             f"{n} das {maior.qtd} barras correm pelo {ap.nome} com as {n} do vão vizinho; as "
                             f"{resto.qtd} que sobram param 10φ além da face (D-2000)"))


def _positivos_sobre_o_apoio(barras: list[BarraViga], res: ResultadoViga, ent, ini: float, fim: float, lb, as_extra,
                             comprimentos: list, avisos: list) -> set[str]:
    """CAL.17 (D-2704): apoio interno com momento positivo (envoltória, sem decalar, > 0 entre as faces). Ali não vale
    parar as barras 10φ além da face (18.3.2.4.1, último parágrafo) nem o corte pelo apoio: o pico do positivo pode estar
    nele (apoio em viga flexível, pilar que nasce em viga). As principais de baixo que chegam ao apoio, também as cortadas:

    1. de mesma bitola dos dois lados, com a mesma largura e o mesmo fundo, viram uma barra só na menor quantidade, se
       couber em 12 m (é o que o TQS faz: a As do vão inteira nas duas faces do apoio, VIGAS.REP da obra-padrão de
       transição);
    2. as que sobram dos dois lados se emendam sobre o eixo: cada uma passa ℓb·ρ dele, ρ = As que falta às corridas/As
       delas ≤ 1, e ao menos ℓ0t,mín/2, com ℓ0t = α0t·ℓb,nec e α0t = 2 (9.5.2.2.1). A As pedida é a maior entre a do Md
       positivo da decalada e a mínima (17.3.5.2.1), mais o ΔAsl da torção (`as_extra(apoio)`);
    3. as que sobram de um lado só vão até onde as outras bastam para a decalada, mais ℓb (18.3.2.3.1).
    Nunca encurta. A barra que passaria de 12 m para neles, e a da viga de fundo mais baixo para dentro do apoio (do outro
    lado sairia do concreto); a emenda anda para o lado delas. Se nem assim couber, vai a parte que cabe, com aviso, e a
    V.6b cobre o que faltar do momento, contando a barra pela fração ancorada (`_zonas_do_positivo`). `lb(φ)`: ℓb (m)
    embaixo. Devolve os nomes dos apoios emendados, em que a CAL.10 não entra."""
    env, dec = res.envoltoria, res.decalada
    emendados: set[str] = set()

    def fundo(s: float) -> tuple[float, float]:
        b_, h_ = ent.secao(s)
        return round(b_, 4), round(ent.desnivel(s) + h_, 4)

    def area(b: BarraViga) -> float:
        return b.qtd * pm.area_barra(b.phi)

    def trocar(velha: BarraViga, nova: BarraViga) -> None:
        barras[next(i for i, x in enumerate(barras) if x is velha)] = nova

    def esticar(b: BarraViga, ap: ApoioViga, para_a_direita: bool, alvo: float, por: str,
                avisar: bool = False) -> None:
        pode = min(alvo, b.s1 + folga(b, ap, True)) if para_a_direita else max(alvo, b.s0 - folga(b, ap, False))
        falta_ = alvo - pode if para_a_direita else pode - alvo
        if avisar and falta_ > 1e-3:
            por_que = "no limite de 12 m" if not degrau(ap, para_a_direita) else "no degrau do fundo da viga"
            aviso = (f"{b.qtd} Ø{_b(b.phi)} inferior em {ap.nome}: com momento positivo no apoio, a barra para "
                     f"{por_que}, {_n(falta_ * CM, 0)} cm antes do pedido; confira a emenda (D-2704).")
            if aviso not in avisos:
                avisos.append(aviso)
        nova = replace(b, s1=round(max(b.s1, min(pode, fim)), 4)) if para_a_direita \
            else replace(b, s0=round(min(b.s0, max(pode, ini)), 4))
        if abs(nova.s0 - b.s0) < 1e-6 and abs(nova.s1 - b.s1) < 1e-6:
            return
        trocar(b, nova)
        comprimentos.append((f"{b.qtd} Ø{_b(b.phi)} inferior em {ap.nome}",
                             f"s = {_n(nova.s0, 3)} a {_n(nova.s1, 3)} m", por))

    def degrau(ap: ApoioViga, para_a_direita: bool) -> bool:
        """O fundo sobe do lado para onde a barra vai: ela sairia do concreto depois do apoio."""
        de, para = fundo(ap.s0 - 1e-4)[1], fundo(ap.s1 + 1e-4)[1]
        return (de - para if para_a_direita else para - de) > 1e-3

    def folga(b: BarraViga, ap: ApoioViga, para_a_direita: bool) -> float:
        """Quanto (m) a barra ainda pode crescer: até os 12 m e, no degrau do fundo, até o cobrimento da face oposta."""
        ate_12 = max(0.0, math.floor(COMPRIMENTO_MAXIMO_CM - b.comprimento) / CM)
        if not degrau(ap, para_a_direita):
            return ate_12
        c = res.parametros.cobrimento
        return min(ate_12, max(0.0, ap.s1 - c - b.s1 if para_a_direita else b.s0 - ap.s0 - c))

    def resistido(outras: list[BarraViga], x: float) -> float:
        return sum(b.qtd * b.mrd_barra * _fracao_reta(b, x, lb(b.phi), b.gancho_e > 0.0, b.gancho_d > 0.0)
                   for b in outras if b.s0 - 1e-6 <= x <= b.s1 + 1e-6)

    for ap in sorted(ent.apoios, key=lambda a: a.s0):
        if not _apoio_com_positivo(ap, ent, env, ini, fim):
            continue

        def lados() -> tuple[list[BarraViga], list[BarraViga]]:
            inf = [b for b in barras if b.face == INFERIOR and b.papel == PRINCIPAL and b.mrd_barra > 0]
            esq = [b for b in inf if b.s0 < ap.s0 - 1e-6 and ap.s0 - 1e-6 <= b.s1 <= ap.s1 + 0.6]
            dir_ = [b for b in inf if b.s1 > ap.s1 + 1e-6 and ap.s0 - 0.6 <= b.s0 <= ap.s1 + 1e-6]
            ambos = {id(b) for b in esq} & {id(b) for b in dir_}
            return [b for b in esq if id(b) not in ambos], [b for b in dir_ if id(b) not in ambos]

        while fundo(ap.s0 - 1e-4) == fundo(ap.s1 + 1e-4):               # 1. barra só com a do vão vizinho
            esq, dir_ = lados()
            pares = [(e.qtd != d.qtd, -min(e.qtd, d.qtd), i, j) for i, e in enumerate(esq) for j, d in enumerate(dir_)
                     if e.phi == d.phi and replace(e, s1=d.s1, gancho_d=d.gancho_d).comprimento <= COMPRIMENTO_MAXIMO_CM]
            if not pares:
                break
            *_ordem, i, j = min(pares)
            e, d = esq[i], dir_[j]
            n = min(e.qtd, d.qtd)
            junta = replace(e, qtd=n, s1=d.s1, gancho_d=d.gancho_d, ancorada_d=d.ancorada_d,
                            mrd_barra=min(e.mrd_barra, d.mrd_barra), descricao=f"positivo contínuo sobre {ap.nome}")
            trocar(e, junta)
            if d.qtd > n:
                trocar(d, replace(d, qtd=d.qtd - n))
            else:
                del barras[next(k for k, x in enumerate(barras) if x is d)]
            if e.qtd > n:
                barras.insert(next(k for k, x in enumerate(barras) if x is junta) + 1, replace(e, qtd=e.qtd - n))
            comprimentos.append((f"{n} Ø{_b(junta.phi)} inferior, contínuas sobre {ap.nome}",
                                 f"s = {_n(junta.s0, 3)} a {_n(junta.s1, 3)} m",
                                 "momento positivo no apoio: barra só nos dois vãos (18.3.2.4.1; D-2704)"))

        esq, dir_ = lados()
        if esq and dir_:                              # 2. emenda sobre o eixo
            corridas = [b for b in barras if b.face == INFERIOR and b.papel == PRINCIPAL and b.mrd_barra > 0
                        and b.s0 < ap.s0 - 0.6 and b.s1 > ap.s1 + 0.6 and not any(b is x for x in esq + dir_)]
            meia = max([ap.largura / 2] + [lb(b.phi) for b in esq + dir_])
            md = max(0.0, extremo(dec.x, dec.m_max, ap.centro - meia, ap.centro + meia, maior=True)[1])
            por_cm2 = min(b.mrd_barra / pm.area_barra(b.phi) for b in esq + dir_ + corridas)       # kN·m por cm²
            as_min, delta = as_extra(ap)
            pedida = max(md / por_cm2, as_min) + delta
            falta = pedida - sum(area(b) for b in corridas)
            if falta > 1e-9:
                emendados.add(ap.nome)
                l0 = []
                for grupo in (esq, dir_):
                    rho = min(1.0, falta / sum(area(b) for b in grupo))
                    l0 += [max(ALFA_0T_TODAS * lb(b.phi) * max(rho, 0.3), 15.0 * b.phi / 1000.0, 0.20) for b in grupo]
                l0_ = _para_cima_5(max(l0) * CM) / CM
                por = (f"momento positivo no apoio: emenda ℓ0t = {_n(l0_ * CM, 0)} cm sobre o eixo (α0t = 2; As = "
                       f"{_n(pedida)} cm² no apoio, {_n(max(falta, 0.0))} cm² nas emendadas; 9.5.2.2.1, 18.3.2.4.1; D-2704)")
                # a barra que não pode crescer tanto (12 m, degrau do fundo) para antes, e a emenda anda inteira para o lado dela
                a_dir, a_esq = ap.centro + l0_ / 2, ap.centro - l0_ / 2
                falta_e = max(0.0, a_dir - min(b.s1 + folga(b, ap, True) for b in esq))
                falta_d = max(0.0, max(b.s0 - folga(b, ap, False) for b in dir_) - a_esq)
                if falta_e == 0.0 or falta_d == 0.0:
                    a_dir, a_esq = a_dir + falta_d - falta_e, a_esq + falta_d - falta_e
                for b in esq:
                    esticar(b, ap, True, a_dir, por, avisar=True)
                for b in dir_:
                    esticar(b, ap, False, a_esq, por, avisar=True)
            # a decalada junto da face pode passar do que o vão tem (o aℓ do vizinho é outro) antes de a barra que chega
            # ancorar: a do lado de lá cobre a falta com ℓb inteiro (18.3.2.3.1)
            zona = max(lb(b.phi) for b in esq + dir_)
            for para_a_direita, faixa in ((False, (ap.s0 - zona, ap.centro)), (True, (ap.centro, ap.s1 + zona))):
                inf = [b for b in barras if b.face == INFERIOR and b.papel == PRINCIPAL]
                faltas = [(x, m - resistido(inf, x)) for x, m in zip(dec.x, dec.m_max)
                          if faixa[0] <= x <= faixa[1] and m > resistido(inf, x) * (1 + 1e-6) + 1e-6]
                chegam = [b for b in lados()[0 if para_a_direita else 1]
                          if (b.s1 if para_a_direita else -b.s0) > (ap.centro if para_a_direita else -ap.centro)]
                if not faltas or not chegam:
                    continue
                maior = max(f for _x, f in faltas)
                b = min(chegam, key=lambda b: (b.qtd * b.mrd_barra < maior, area(b)))
                p = max(x for x, _f in faltas) if para_a_direita else min(x for x, _f in faltas)
                esticar(b, ap, para_a_direita, p + lb(b.phi) if para_a_direita else p - lb(b.phi),
                        f"momento positivo no apoio: a decalada pede mais {_n(maior)} kN·m até {_n(p, 3)} m; + ℓb = "
                        f"{_n(lb(b.phi) * CM, 1)} cm (18.3.2.3.1; D-2704)")
            continue
        for b, para_a_direita in [(b, True) for b in esq] + [(b, False) for b in dir_]:           # 3. de um lado só
            outras = [x for x in barras if x is not b and x.face == INFERIOR and x.papel == PRINCIPAL]
            meio, perto = 0.5 * (b.s0 + b.s1), lb(b.phi)
            # os pontos em que as outras não bastam, do vão da barra para fora: só o trecho contínuo que toca o apoio
            xs, toca = [], False
            for x, m in sorted(zip(dec.x, dec.m_max), reverse=not para_a_direita):
                if (x < meio) if para_a_direita else (x > meio):
                    continue
                if m > resistido(outras, x) + TOL:
                    xs.append(x)
                    toca = toca or ap.s0 - perto <= x <= ap.s1 + perto
                elif toca:
                    break
                else:
                    xs = []
            if not toca:
                continue
            if xs:
                p = max(xs) if para_a_direita else min(xs)
                esticar(b, ap, para_a_direita, p + lb(b.phi) if para_a_direita else p - lb(b.phi),
                        f"momento positivo no apoio: as outras barras bastam a partir de {_n(p, 3)} m; + ℓb = "
                        f"{_n(lb(b.phi) * CM, 1)} cm (18.3.2.3.1; D-2704)")
    return emendados


def massa_kg(arm: ArmacaoViga) -> float:
    """Peso de aço (kg) das posições da armação: Σ quantidade × comprimento × massa linear (NBR 7480)."""
    return sum(p.quantidade * p.grupos * p.comprimento_cm / 100.0 * ferros.massa_linear(p.bitola_mm)
               for p in arm.posicoes())


def armar_viga(res: ResultadoViga, par: ParametrosArmacao = ParametrosArmacao()) -> ArmacaoViga:
    """Barras longitudinais, ancoragens, estribos e posições da viga (ver o cabeçalho). D-3134: com armadura de montagem em
    apoio sem negativo, a viga é armada também com a mínima da norma ali, e fica a mais leve (empate: menos posições): na
    viga curta a barra corrida do outro apoio já cobre o vão, e uma segunda posição só somaria aço."""
    arm = _armar_com_ou_sem_finas(res, par)
    if all(x.as_min_norma is None for x in res.flexao):
        return arm

    def na_norma(secoes):
        return tuple(x if x.as_min_norma is None else replace(x, resultado=replace(x.resultado, as_min=x.as_min_norma),
                                                              as_min_norma=None) for x in secoes)
    try:
        alt = _armar_com_ou_sem_finas(replace(res, flexao=na_norma(res.flexao), flexao_lados=na_norma(res.flexao_lados)), par)
    except (fx.ErroEntrada, dt.ErroDetalhamento):
        return arm
    return min(arm, alt, key=_mais_leve)


def _mais_leve(arm: ArmacaoViga) -> tuple:
    """A ordem entre armações da mesma viga: antes da massa, a que cobre a As′ de mais apoios (V.8f): a que não cobre é mais leve."""
    return len(arm.sem_comprimida), round(massa_kg(arm), 1), len(arm.posicoes())


def _armar_com_ou_sem_finas(res: ResultadoViga, par: ParametrosArmacao) -> ArmacaoViga:
    """A armação da viga. Com `porta_ao_menos_estribo`
    (CAL.6, D-1826) o porta-estribo sobe à bitola do estribo mais grosso; com `comparar_sem_finas` (D-1827) a viga é
    armada também sem as bitolas abaixo de `PHI_FINA` e fica a armação de menor peso (empate: menos posições)."""
    if par.porta_ao_menos_estribo and res.cortante:
        phi_est = max(t.estribos.phi for t in res.cortante)
        if phi_est > par.phi_porta + 1e-9:
            par = replace(par, phi_porta=phi_est)
    arm = _armar_viga(res, par)
    finas = [x for x in par.bitolas_flexao if x < PHI_FINA - 1e-9]
    if not par.comparar_sem_finas or (not finas and par.phi_porta >= PHI_FINA - 1e-9):
        return arm
    grossas = tuple(x for x in par.bitolas_flexao if x >= PHI_FINA - 1e-9)
    try:
        alt = _armar_viga(res, replace(par, bitolas_flexao=grossas, phi_porta=max(par.phi_porta, PHI_FINA)))
    except (fx.ErroEntrada, dt.ErroDetalhamento):
        return arm
    # peso a 0,1 kg (o arredondamento dos comprimentos não troca a armação); no empate, menos posições
    if _mais_leve(alt) < _mais_leve(arm):
        alt.comprimentos.append(("Bitolas", "sem as finas (abaixo de ø10)",
                                 f"{_n(massa_kg(alt), 1)} kg × {_n(massa_kg(arm), 1)} kg com elas (D-1827)"))
        return alt
    return arm


def _armar_viga(res: ResultadoViga, par: ParametrosArmacao) -> ArmacaoViga:
    """Barras longitudinais, ancoragens, estribos e posições da viga com as bitolas de `par`."""
    ent, pv, crit = res.entrada, res.parametros, res.parametros.crit
    if pv.fyk not in ACO_TABELA:
        raise fx.ErroEntrada(f"Aço da armadura longitudinal com fyk = {pv.fyk:g} MPa: use CA-50 ou CA-60.")
    bw, h, c = ent.b * CM, ent.h * CM, pv.cobrimento * CM
    # D-411: com variação de seção, cada vão e cada apoio usam a seção deles; o que corre a viga toda (porta-estribos,
    # torção em cima e embaixo) fica com a menor largura e a menor altura (hipótese conservadora)
    if ent.secoes:
        bw, h = min(x for _s, x, _h in ent.secoes) * CM, min(x for _s, _b, x in ent.secoes) * CM
    phit, phi = pv.phi_estribo, pv.phi_long
    ini, fim = ent.s_inicio + pv.cobrimento, ent.s_fim - pv.cobrimento
    conc, aco = fx.concreto(pv.fck, crit), fx.aco(pv.fyk, crit)
    env = res.envoltoria
    vaos = sorted(ent.vaos, key=lambda v: v.s0)
    apoios = sorted(ent.apoios, key=lambda a: a.s0)
    a_l = {t.vao: t.a_l for t in res.cortante}
    cortantes = {t.vao: t for t in res.cortante}
    flex = {s.rotulo: s for s in res.flexao}
    barras: list[BarraViga] = []
    ancoragens: list[Ancoragem] = []
    avisos: list[str] = []
    comprimentos: list[tuple[str, str, str]] = []

    def fbd_boa(phi_: float, topo: bool, h_: float | None = None) -> bool:
        h_ = h if h_ is None else h_
        y = h_ - c - phi_ / 20.0 if topo else c + phi_ / 20.0
        return boa_aderencia(y, h_)

    def lb(phi_: float, topo: bool, h_: float | None = None) -> float:
        return lb_cm(fck_das_barras(ent, pv, topo), phi_, pv.fyk, fbd_boa(phi_, topo, h_), crit) / CM          # m

    def barra(face, qtd, phi_, sa, sb, ge, gd, desc, mrd=0.0, papel=PRINCIPAL) -> BarraViga:
        b = BarraViga(face, qtd, phi_, max(sa, ini), min(sb, fim), ge, gd, desc, mrd, papel)
        barras.append(b)
        return b

    def ponta(s: float) -> bool:
        return s <= ini + 1e-6 or s >= fim - 1e-6

    def vao_do_lado(apoio: ApoioViga, direita: bool) -> VaoViga | None:
        return next((v for v in vaos if (v.apoio_esq is apoio if direita else v.apoio_dir is apoio)), None)

    def arranjo(n: int, phi_: float, bw_: float | None = None, positivo: bool = True) -> dt.Arranjo:
        largura = ent.largura_das_barras((bw if bw_ is None else bw_) / CM, positivo) * CM
        return dt.arranjar(n, phi_, largura, c, phit, par.brita,
                           par.vibrador_na(INFERIOR if positivo else SUPERIOR))

    def mrd(arr: dt.Arranjo, positivo: bool, bh: tuple[float, float] | None = None,
            mesa: fx.Secao | None = None) -> float:
        """MRd (kN·m) da seção (bh em cm; None = a da viga) com o arranjo real (17.2.2); `mesa`: a seção T da flexão
        (VT.1, D-1631), cujas abas entram no positivo."""
        b_, h_ = (bw, h) if bh is None else bh
        sec_, conc_ = fx.secao(ent.alma(b_ / CM) * CM, h_), conc
        if positivo and mesa is not None and mesa.tipo == pm.SECAO_T and mesa.hf < h_:
            sec_, conc_ = fx.secao(sec_.bw, h_, sec_.bw + mesa.bf - mesa.bw, mesa.hf), concreto_da_mesa(ent, pv)
        elif not positivo and mesa is not None and mesa.abas_inf > 0 and mesa.hi < h_:              # D-3153
            sec_ = fx.secao(sec_.bw, h_, inf=(sec_.bw + mesa.abas_inf, mesa.hi))
        return fx.verificar(sec_, _camadas(arr, h_), conc_, aco, positivo=positivo, crit=crit).mrd / CM

    def torcao_vao(v) -> float:
        """ΔAsl (cm²) de cima ou de baixo do vão (17.5.1.6 b); 0 sem torção ou abaixo de `tsd_ruido` (D-408)."""
        t = cortantes.get(v.indice)
        if t is None or t.torcao is None or t.tsd < par.tsd_ruido:
            return 0.0
        return t.torcao.asl_face(True)

    def delta_torcao(sf: SecaoFlexao) -> float:
        """D-408 (resposta do Eng. Rodrigo, 18/11/2026: «sim», como no TQS): o ΔAsl de cima e de baixo soma à
        armadura de flexão da seção; no apoio, o maior dos vãos vizinhos."""
        if sf.rotulo.startswith("Apoio"):
            ap = next((a for a in apoios if f"Apoio {a.nome}" == sf.rotulo), None)
            perto = [v for v in vaos if ap is not None and (v.apoio_esq is ap or v.apoio_dir is ap)]
        else:
            perto = [v for v in vaos if v.s0 - 1e-6 <= sf.s <= v.s1 + 1e-6][:1]
        return max([0.0] + [torcao_vao(v) for v in perto])

    automaticas: dict[str, float] = {}               # D-1030: rótulo da seção → φ escolhida (`bitolas_flexao`)

    def as_comp_do_apoio(apoio: ApoioViga | None) -> float:
        """D-2621: As′ (cm²) que o negativo do apoio pede embaixo: a maior entre a do dimensionamento e a da conta do vão
        do TQS (D-2569); 0 sem armadura dupla ou com o critério desligado."""
        s = flex.get(f"Apoio {apoio.nome}") if apoio is not None and par.comprimida_do_apoio else None
        if s is None or not s.resultado.armadura_dupla:
            return 0.0
        return max(s.resultado.as_comp, s.as_comp_vao or 0.0)

    def alem_da_face(apoio: ApoioViga, qtd: int, phi_: float, h_: float) -> float:
        """Quanto (m) as barras de baixo passam da face do apoio interno: 10φ (18.3.2.4 c) e, com As′ a cobrir, o
        ℓb,nec = ℓb·As′/As,ef da barra reta comprimida (9.4.2.5), no mínimo 0,3·ℓb, 10φ e 10 cm (D-2621)."""
        dez, comp = 10 * phi_ / 1000.0, as_comp_do_apoio(apoio)
        if comp <= 0.0:
            return dez
        l_b = lb(phi_, False, h_)
        return max(dez, 0.10, 0.3 * l_b, l_b * min(1.0, comp / (qtd * pm.area_barra(phi_))))

    def porta_de_baixo(v: VaoViga, bh: tuple[float, float]) -> tuple[int, float, str]:
        """(n, φ, complemento da descrição) do porta-estribos de baixo do vão sem positivo ou do balanço; com As′ num
        dos apoios dele, as barras que a cobrem (φ `phi_comp` ou a menor acima dela que caiba na largura) (D-2621)."""
        comp = max(as_comp_do_apoio(v.apoio_esq), as_comp_do_apoio(v.apoio_dir))
        if comp > n_porta * pm.area_barra(par.phi_porta) + 1e-9:
            base = max(par.phi_porta, par.phi_comp)
            for phi_ in [base] + sorted(x for x in par.bitolas if x > base + 1e-9):     # V.8f: se não cabem, a bitola seguinte
                n = max(n_porta, dt.barras_para_area(comp, phi_))
                try:
                    if max(b.prof for b in arranjo(n, phi_, bh[0]).barras) < bh[1] / 2:
                        return n, phi_, " e As′"
                except dt.ErroDetalhamento:
                    continue
        return n_porta, par.phi_porta, ""

    def armadura(sf: SecaoFlexao, positivo: bool, bh: tuple[float, float] | None = None, ramos: int = 2,
                 as_minima: float = 0.0) -> tuple[int, dt.Arranjo, float, float]:
        """(n, arranjo, MRd, φ): n barras pela As do V.5 e, se o arranjo real (camadas a mais baixam o d) não resiste a
        |Md|, mais uma barra até resistir (17.2.2), no máximo o dobro; com As′ o MRd só das tracionadas fica para o
        aviso de cobertura. Com estribo de 4 ou 6 ramos (D-412), n ≥ ramos com todas na 1ª camada (uma por vértice):
        entre φ `phi_long` e as bitolas menores até `phi_min_vertices`, a de menor área de aço (empate: a maior φ).
        `as_minima` (cm²): área que as barras têm de cobrir de todo modo (a As′ dos apoios, D-2621)."""
        bw_ = None if bh is None else bh[0]
        as_total = max(sf.resultado.as_adotada + delta_torcao(sf), as_minima)     # D-408: ΔAsl somado à flexão (TQS)

        def com(phi_: float, n_min: int):
            nb = max(n_min, dt.barras_para_area(as_total, phi_))
            arr = arranjo(nb, phi_, bw_, positivo)
            m_rd = mrd(arr, positivo, bh, sf.resultado.sec)
            limite = 2 * nb
            while not sf.resultado.armadura_dupla and m_rd < abs(sf.md) * (1 - 1e-9) and nb < limite:
                try:
                    novo = arranjo(nb + 1, phi_, bw_, positivo)
                    m_novo = mrd(novo, positivo, bh, sf.resultado.sec)
                except (dt.ErroDetalhamento, fx.ErroEntrada):    # D-2622: camadas até sair da seção (fina demais)
                    break
                nb, arr, m_rd = nb + 1, novo, m_novo
            return nb, arr, m_rd, phi_

        impostas_ = dict(par.bitolas_impostas)
        imposta = impostas_.get(sf.rotulo) or impostas_.get(sf.rotulo.partition("(negativo")[0] + "(negativo)"
                                                            if "(negativo" in sf.rotulo else "")   # D-2707
        if imposta:
            # φ imposta pelo engenheiro: a quantidade sai da As e do MRd com ela; com 4 ou 6 ramos, n ≥ ramos (D-412)
            return com(float(imposta), ramos if ramos > 2 and par.barra_nos_vertices else 2)
        if par.bitolas_flexao:
            # D-1030: a bitola × n de menor área entre as `bitolas_flexao` que resiste (As + ΔAsl e MRd do arranjo real),
            # no mínimo 2 barras (n ≥ ramos, todas na 1ª camada, com 4 ou 6 ramos, D-412), no máximo
            # `max_barras_flexao` barras na face quando alguma bitola cabe nesse limite; empate: a maior φ
            vertices = ramos > 2 and par.barra_nos_vertices
            escolhas = []
            for phi_ in sorted(x for x in par.bitolas_flexao if any(abs(x - y) < 1e-9 for y in par.bitolas)):
                try:
                    nb, arr, m_rd, _f = com(phi_, ramos if vertices else 2)
                except (dt.ErroDetalhamento, fx.ErroEntrada):    # D-2622: essa bitola não cabe; tenta a seguinte
                    continue
                if vertices and not (arr.por_camada and arr.por_camada[0] >= ramos):
                    continue
                if par.fina_demais(phi_, nb):                     # D-1825
                    continue
                if not sf.resultado.armadura_dupla and m_rd < abs(sf.md) * (1 - 1e-9):
                    continue                          # não resiste nem com o dobro das barras
                demais = bool(par.max_barras_flexao) and nb > par.max_barras_flexao
                escolhas.append((demais, round(nb * pm.area_barra(phi_), 6), -phi_, (nb, arr, m_rd, phi_)))
            if escolhas:
                # menos barras (bitola maior) quando a área fica até `folga_bitola_flexao` acima da menor: 2 ø12,5 no
                # lugar de 3 ø10, 2 ø16 no lugar de 3 ø12,5 (RELGER do edifício de teste, D-1030)
                melhor = min(escolhas, key=lambda o: o[:3])
                perto = [o for o in escolhas if o[0] == melhor[0]
                         and o[1] <= melhor[1] * (1.0 + par.folga_bitola_flexao) + 1e-9]
                escolhida = min(perto, key=lambda o: (o[3][0], o[1]))[3]
                automaticas[sf.rotulo] = escolhida[3]
                return escolhida
        if ramos <= 2 or not par.barra_nos_vertices:
            return com(phi, 2)
        opcoes = []
        for phi_ in [x for x in par.bitolas if par.phi_min_vertices - 1e-9 <= x <= phi + 1e-9]:
            try:
                nb, arr, m_rd, _f = com(phi_, ramos)
            except (dt.ErroDetalhamento, fx.ErroEntrada):        # D-2622
                continue
            if arr.por_camada and arr.por_camada[0] >= ramos:
                opcoes.append((nb * pm.area_barra(phi_), -phi_, (nb, arr, m_rd, phi_)))
        if not opcoes:
            avisos.append(f"{sf.rotulo}: não cabem {ramos} barras na 1ª camada para os vértices do estribo de "
                          f"{ramos} ramos (D-412).")
            return com(phi, 2)
        return min(opcoes, key=lambda o: (round(o[0], 6), o[1]))[2]

    def ancoragem_ponta(lado: int, qtd: int, phi_: float):
        """(perna em cm, Ancoragem ou None) da peça de cima que chega à ponta `lado` (0 = início, 1 = fim) da viga: no
        apoio extremo, o gancho calculado com As,calc = As,ef (a favor da segurança, como o reforço); na ponta livre do
        balanço, a perna mínima (sem Ancoragem)."""
        apoio = apoios[0] if lado == 0 else apoios[-1]
        if (apoio.s0 <= ini + 1e-6) if lado == 0 else (apoio.s1 >= fim - 1e-6):
            area = qtd * pm.area_barra(phi_)
            a = ancoragem(f"{qtd} Ø{_b(phi_)} (superior) em {apoio.nome}", fck_das_barras(ent, pv, True), phi_, pv.fyk, fbd_boa(phi_, True),
                          area, area, apoio.largura * CM - c, h - 2 * c, crit)
            return min(a.perna, h - 2 * c), a
        return perna_minima(phi_, pv.fyk), None

    def m_apoio(apoio: ApoioViga) -> float:
        return extremo(env.x, env.m_min, apoio.s0, apoio.s1, maior=False)[1]

    pm_porta = perna_minima(par.phi_porta, pv.fyk)
    grampos_anc: list[GrampoAncoragem] = []
    # um porta-estribos por ramo do estribo (D-406): com 4 ou 6 ramos, cada canto dos estribos entrelaçados tem a sua
    # barra; nas faces sem positivo ou sem negativo as barras corridas seguram todos os ramos
    n_porta = max([2] + [t.estribos.ramos for t in res.cortante])
    # D-408: onde só há porta-estribos em cima, eles levam o ΔAsl de torção do vão
    n_porta = max([n_porta] + [math.ceil(torcao_vao(v) / pm.area_barra(par.phi_porta) - 1e-9) for v in vaos])

    # positivos de cada vão
    positivos_aos_apoios: dict[int, BarraViga] = {}
    for v in vaos:
        if v.balanco:
            raiz = v.apoio_dir if v.apoio_esq is None else v.apoio_esq
            bh_ = tuple(x * CM for x in ent.secao_vao(v))
            n_b, phi_b, mais = porta_de_baixo(v, bh_)
            p10 = 10 * phi_b / 1000.0                 # passa da outra face do apoio: com a As′, ao menos ℓb,nec da raiz
            if as_comp_do_apoio(raiz) > 0.0:
                p10 = max(p10, alem_da_face(raiz, n_b, phi_b, bh_[1]) - raiz.largura)
            pm_b = perna_minima(phi_b, pv.fyk)
            if v.apoio_esq is None:
                barra(INFERIOR, n_b, phi_b, ini, raiz.s1 + p10, pm_b, 0.0, f"porta-estribos{mais} do balanço",
                      papel=PORTA)
            else:
                barra(INFERIOR, n_b, phi_b, raiz.s0 - p10, fim, 0.0, pm_b, f"porta-estribos{mais} do balanço",
                      papel=PORTA)
            continue
        sf: SecaoFlexao | None = flex.get(f"Vão {v.indice}")
        bwv, hv = (x * CM for x in ent.secao_vao(v))                    # D-411: a seção do vão
        if sf is None:
            n_b, phi_b, mais = porta_de_baixo(v, (bwv, hv))
            positivos_aos_apoios[v.indice] = barra(
                INFERIOR, n_b, phi_b, v.s0 - alem_da_face(v.apoio_esq, n_b, phi_b, hv),
                v.s1 + alem_da_face(v.apoio_dir, n_b, phi_b, hv), 0.0, 0.0,
                f"porta-estribos{mais} (sem positivo)", papel=PORTA)
            continue
        r = sf.resultado
        ramos_v = cortantes[v.indice].estribos.ramos
        comp_v = max(as_comp_do_apoio(v.apoio_esq), as_comp_do_apoio(v.apoio_dir))
        try:
            nb, arr, m_rd, phi_v = armadura(sf, True, (bwv, hv), ramos_v, comp_v)
        except (dt.ErroDetalhamento, fx.ErroEntrada):  # a As′ não cabe embaixo: o positivo de antes, com o aviso do apoio
            if comp_v <= 0.0:
                raise
            comp_v = 0.0
            nb, arr, m_rd, phi_v = armadura(sf, True, (bwv, hv), ramos_v)
        frac = 1 / 3                                  # 18.3.2.4 a
        for apoio in (v.apoio_esq, v.apoio_dir):
            if abs(min(m_apoio(apoio), 0.0)) > 0.5 * sf.md:
                frac = 1 / 4
        n_corr = min(nb, max(2, math.ceil(nb * frac - 1e-9)))
        if r.as_min >= r.as_calc - 1e-12:             # armadura mínima governa: todas vão aos apoios
            n_corr = nb
        n_corr = max(n_corr, min(nb, ramos_v))        # D-412: uma barra em cada vértice do estribo até os apoios
        if comp_v > 0.0:                              # D-2621: as que cobrem a As′ das pontas vão aos apoios
            n_corr = max(n_corr, min(nb, dt.barras_para_area(comp_v, phi_v)))
        t = None
        if nb > n_corr:                               # corte: onde Md passa da capacidade das que vão aos apoios
            cap = m_rd * n_corr / nb
            t = _trecho(env.x, env.m_max, sf.s, cap, True)
            if t is None:                             # essa capacidade já cobre o vão: todas vão aos apoios
                n_corr = nb
        boa = fbd_boa(phi_v, False, hv)
        if t is not None and par.juntar_positivo_cortado:
            # CAL.4 (D-1739): o cortado que já chega às duas pontas das que vão aos apoios vai aos apoios com elas
            l_b, a_lk = lb(phi_v, False, hv), a_l[v.indice]
            ext_e, ext_d = vao_do_lado(v.apoio_esq, False) is None, vao_do_lado(v.apoio_dir, True) is None
            pe = ini if ext_e else v.apoio_esq.s1 - 10 * phi_v / 1000.0
            pd = fim if ext_d else v.apoio_dir.s0 + 10 * phi_v / 1000.0
            if t[0] - a_lk - l_b <= pe + 1e-6 and t[1] + a_lk + l_b >= pd - 1e-6:
                comprimentos.append((f"{nb - n_corr} Ø{_b(phi_v)} inferior, vão {v.indice}",
                                     "até os apoios, com as outras (D-1739)",
                                     f"o corte (Md > {_n(cap)} kN·m de {_n(t[0], 3)} a {_n(t[1], 3)} m, + aℓ + ℓb) "
                                     "chega às pontas das que vão aos apoios"))
                n_corr, t = nb, None
        tr = cortantes[v.indice]
        as_rst_vao = tr.a_l * CM / tr.cortante.d_banzo * tr.vsd / aco.fyd   # 18.3.2.4.1: Rst = (aℓ/d)·Vd
        ganchos, pontas = [], []
        for apoio, direita in ((v.apoio_esq, False), (v.apoio_dir, True)):
            if vao_do_lado(apoio, direita) is None:   # apoio extremo: gancho calculado, até o cobrimento
                as_rst = as_rst_vao
                if par.ancoragem_cortante_do_apoio:
                    # D-2110: Vd do próprio apoio (18.3.2.4.1, «Vd a força cortante no apoio»), nunca acima da do vão
                    vd = cortante_no_apoio(env, apoio, direita, ini, fim)
                    as_rst = tr.a_l * CM / tr.cortante.d_banzo * min(vd, tr.vsd) / aco.fyd
                if par.ancoragem_momento_apoio:
                    # D-2112: Fsd = MSd/z + (aℓ/d)·VSd (18.3.2.4 b, Emenda 1:2026), MSd/z pela armadura de tração do
                    # dimensionamento da seção do vão com o MSd positivo do apoio
                    md_ap = momento_no_apoio_extremo(env, apoio, direita, hv / CM, ini, fim)
                    if md_ap > 1e-6:
                        rs = sf.resultado
                        as_m = fx.dimensionar_md(rs.sec.bw / CM, rs.sec.h / CM, rs.d_linha / CM, pv.fck, md_ap, pv.fyk,
                                                 bf=rs.sec.bf / CM if rs.sec.hf > 0 else None,
                                                 hf=rs.sec.hf / CM if rs.sec.hf > 0 else None, crit=crit).as_calc
                        comprimentos.append((f"força a ancorar em {apoio.nome}", f"MSd = {_n(md_ap)} kN·m > 0",
                                             f"Fsd/fyd = MSd/(z·fyd) + (aℓ/d)·VSd/fyd = {_n(as_m, 2)} + "
                                             f"{_n(as_rst, 2)} = {_n(as_m + as_rst, 2)} cm² (18.3.2.4 b, D-2112)"))
                        as_rst += as_m
                a = ancoragem(f"{n_corr} Ø{_b(phi_v)} (inferior) em {apoio.nome}", pv.fck, phi_v, pv.fyk, boa, as_rst,
                              n_corr * pm.area_barra(phi_v), apoio.largura * CM - c, hv - 2 * c, crit)
                ancoragens.append(a)
                pontas.append(fim if direita else ini)
                if not a.ok and par.grampo_ancoragem:
                    # o gancho não cabe: barras retas até a ponta e grampo horizontal (D-409)
                    ganchos.append(0.0)
                    grampos_anc.append(_grampo_ancoragem(apoio, direita, as_rst, ini, fim, bwv, hv, c, phit, pv, par,
                                                         comprimentos))
                    continue
                lb_reto, rot_reto = a.lb_nec, "ℓb,nec"
                if par.ancoragem_minimo_como_tqs:         # D-2111: 0,7 aplicado também ao ℓb,mín, como o TQS
                    lb_reto, rot_reto = 0.7 * max(a.lb * a.as_calc / a.as_ef, 0.3 * a.lb, a.phi, 10.0), "0,7·lbe (TQS)"
                if a.ok and par.grampo_ancoragem and par.ancoragem_reta_no_apoio and a.disponivel < lb_reto - 1e-6:
                    # D-2003: o trecho reto no apoio não alcança o ℓb,nec com gancho; o resto da força vai aos grampos
                    # e as barras ficam com o gancho mínimo (9.4.2.3)
                    falta = (lb_reto - a.disponivel) / lb_reto
                    grampos_anc.append(_grampo_ancoragem(
                        apoio, direita, as_rst * falta, ini, fim, bwv, hv, c, phit, pv, par, comprimentos,
                        motivo=f"trecho reto no apoio t − c = {_n(a.disponivel, 1)} cm < {rot_reto} = {_n(lb_reto, 1)} cm "
                               f"(18.3.2.4.1, D-2003); parte da força nos grampos: ({_n(lb_reto, 1)} − "
                               f"{_n(a.disponivel, 1)})/{_n(lb_reto, 1)} = {_n(falta, 3)} de As,rst"))
                    ganchos.append(min(perna_minima(phi_v, pv.fyk), hv - 2 * c))
                    continue
                ganchos.append(min(a.perna, hv - 2 * c))
                if not a.ok:
                    avisos.append(f"Ancoragem de {a.rotulo} insuficiente: ℓb,nec = {_n(a.lb_nec, 1)} cm. Aumente o "
                                  "apoio ou use barras mais finas.")
            else:                                     # apoio interno: 10φ além da face (18.3.2.4 c)
                ganchos.append(0.0)
                alem = alem_da_face(apoio, n_corr, phi_v, hv)               # D-2621: ℓb,nec onde há As′ a cobrir
                pontas.append(apoio.s0 + alem if direita else apoio.s1 - alem)
        positivos_aos_apoios[v.indice] = barra(INFERIOR, n_corr, phi_v, pontas[0], pontas[1], ganchos[0], ganchos[1],
                                               f"positivo do vão {v.indice} (até os apoios)", m_rd / nb)
        if t is not None:
            l_b, a_lk = lb(phi_v, False, hv), a_l[v.indice]
            pa, pb = max(t[0] - a_lk - l_b, pontas[0]), min(t[1] + a_lk + l_b, pontas[1])
            barra(INFERIOR, nb - n_corr, phi_v, pa, pb, 0.0, 0.0, f"positivo do vão {v.indice} (cortado)", m_rd / nb)
            comprimentos.append((f"{nb - n_corr} Ø{_b(phi_v)} inferior, vão {v.indice}",
                                 f"s = {_n(pa, 3)} a {_n(pb, 3)} m",
                                 f"Md > {_n(cap)} kN·m (capacidade das {n_corr} que vão aos apoios) de "
                                 f"{_n(t[0], 3)} a {_n(t[1], 3)} m; + aℓ = {_n(a_lk * CM, 1)} + ℓb = "
                                 f"{_n(l_b * CM, 1)} cm"))
        if r.armadura_dupla:
            # As′ entre as faces; no apoio extremo, até o cobrimento com o gancho mínimo (faz o papel do
            # porta-estribos ali, sem um pedaço de porta-estribos sobre o apoio, V.6c3b)
            nc = dt.barras_para_area(r.as_comp, par.phi_comp)
            pm_comp = perna_minima(par.phi_comp, pv.fyk)
            ext_e, ext_d = vao_do_lado(v.apoio_esq, False) is None, vao_do_lado(v.apoio_dir, True) is None
            barra(SUPERIOR, nc, par.phi_comp, ini if ext_e else v.s0, fim if ext_d else v.s1,
                  pm_comp if ext_e else 0.0, pm_comp if ext_d else 0.0,
                  f"armadura comprimida (As′) do vão {v.indice}", papel=COMPRIMIDA)
        if arr.ah < arr.ah_min - 1e-9:
            avisos.append(f"Vão {v.indice}: espaçamento livre de {_n(arr.ah)} cm menor que ah,mín = "
                          f"{_n(arr.ah_min)} cm (18.3.2.2).")

    if par.juntar_positivos_apoios:                   # CAL.7 (D-1828)
        def emenda_no_apoio(esq: BarraViga, dir_: BarraViga, ap: ApoioViga):
            """CAL.8 (D-1829): as duas barras onde a cadeia parte por passar de 12 m, emendadas por traspasse sobre o
            apoio (18.3.2.4, último parágrafo). ℓ0t = α0t·ℓb,nec ≥ ℓ0t,mín = máx(0,3·α0t·ℓb; 15φ; 200 mm), α0t = 2
            (9.5.2.2.1 e Tabela 9.4: todas as barras emendadas na mesma seção), de 5 em 5 cm para cima, centrado no eixo
            do apoio; ℓb,nec = ℓb·As,calc/As,ef (9.4.2.5) com As,calc/As,ef ≤ Md/MRd (o MRd cresce menos que a área),
            Md o maior positivo da decalada no apoio e no trecho de α0t·ℓb em volta (a favor da segurança). Cada ponta
            fica também a 10φ além da face (18.3.2.4 c). Passando de 12 m, as barras ficam como estavam (None)."""
            l_b = lb(esq.phi, False)
            eixo = (ap.s0 + ap.s1) / 2
            meia = max(ALFA_0T_TODAS * l_b / 2, (ap.s1 - ap.s0) / 2)
            dec = res.decalada
            md = max([0.0] + [m for x, m in zip(dec.x, dec.m_max) if eixo - meia - 1e-9 <= x <= eixo + meia + 1e-9])
            mrd_t = esq.qtd * min(b.mrd_barra for b in (esq, dir_) if b.mrd_barra > 0) \
                if any(b.mrd_barra > 0 for b in (esq, dir_)) else 0.0
            razao = min(1.0, md / mrd_t) if mrd_t > 0 else 1.0
            l0_min = max(0.3 * ALFA_0T_TODAS * l_b, 15.0 * esq.phi / 1000.0, 0.20)
            l0 = _para_cima_5(max(ALFA_0T_TODAS * l_b * razao, l0_min) * CM) / CM
            dez = 10 * esq.phi / 1000.0
            a = replace(esq, s1=round(max(esq.s1, ap.s0 + dez, eixo + l0 / 2), 4))
            b = replace(dir_, s0=round(min(dir_.s0, ap.s1 - dez, eixo - l0 / 2), 4))
            if a.comprimento > COMPRIMENTO_MAXIMO_CM or b.comprimento > COMPRIMENTO_MAXIMO_CM:
                avisos.append(f"{esq.qtd} Ø{_b(esq.phi)} inferior em {ap.nome}: a emenda de {_n(l0 * CM, 0)} cm "
                              f"passaria de {COMPRIMENTO_MAXIMO_CM} cm; ficaram as pontas de antes (D-1829).")
                return None
            comprimentos.append((f"{esq.qtd} Ø{_b(esq.phi)} inferior, emenda sobre {ap.nome}",
                                 f"s = {_n(b.s0, 3)} a {_n(a.s1, 3)} m",
                                 f"traspasse ℓ0t = {_n(l0 * CM, 0)} cm (α0t = 2; Md = {_n(md)} kN·m de "
                                 f"{_n(mrd_t)} kN·m; 9.5.2.2.1, 18.3.2.4; D-1829)"))
            return a, b

        pecas, emendados = _juntar_positivos(barras, vaos, positivos_aos_apoios, ent, comprimentos,
                                             emenda_no_apoio if par.emendar_positivos_apoio else None)
        if par.juntar_parte_positivos:                # CAL.9 (D-2000)
            _juntar_parte_positivos(barras, vaos, pecas, emendados, ent, comprimentos)

    apoios_emendados: set[str] = set()
    if par.positivo_continuo_no_apoio:                # CAL.17 (D-2704)
        def as_do_apoio(ap: ApoioViga) -> tuple[float, float]:
            """(As,mín do positivo dos vãos vizinhos, ΔAsl da torção deles), em cm²."""
            perto = [v for v in vaos if v.apoio_esq is ap or v.apoio_dir is ap]
            secoes = [flex[f"Vão {v.indice}"] for v in perto if f"Vão {v.indice}" in flex]
            return max([s.resultado.as_min for s in secoes], default=0.0), max([torcao_vao(v) for v in perto], default=0.0)

        apoios_emendados = _positivos_sobre_o_apoio(barras, res, ent, ini, fim, lambda f: lb(f, False), as_do_apoio,
                                                    comprimentos, avisos)
        # o aviso da CAL.8 «ficaram as pontas de antes» deixa de valer onde a emenda foi refeita
        avisos[:] = [a for a in avisos if not ("(D-1829)" in a and "pontas de antes" in a
                                               and any(f" em {nome}: " in a for nome in apoios_emendados))]

    if par.positivo_apoio_interno in (POSITIVO_EMENDA, POSITIVO_30PHI):           # CAL.10 (D-2001)
        def traspasse(phi_: float, mrd_barra: float, qtd: int, ap: ApoioViga) -> tuple[float, float]:
            """(ℓ0t em m, Md em kN·m) como na D-1829: ℓ0t = α0t·ℓb,nec ≥ máx(0,3·α0t·ℓb; 15φ; 200 mm), α0t = 2,
            de 5 em 5 cm; ℓb,nec = ℓb·Md/MRd, Md o maior positivo da decalada no apoio e em α0t·ℓb em volta."""
            l_b = lb(phi_, False)
            eixo = ap.centro
            meia = max(ALFA_0T_TODAS * l_b / 2, ap.largura / 2)
            dec = res.decalada
            md = max([0.0] + [m for x, m in zip(dec.x, dec.m_max) if eixo - meia - 1e-9 <= x <= eixo + meia + 1e-9])
            mrd_t = qtd * mrd_barra
            razao = min(1.0, md / mrd_t) if mrd_t > 0 else 1.0
            l0_min = max(0.3 * ALFA_0T_TODAS * l_b, 15.0 * phi_ / 1000.0, 0.20)
            return _para_cima_5(max(ALFA_0T_TODAS * l_b * razao, l0_min) * CM) / CM, md

        def md_positivo(ap: ApoioViga) -> float:
            return max([0.0] + [m for x, m in zip(res.decalada.x, res.decalada.m_max)
                                if ap.s0 - 1e-9 <= x <= ap.s1 + 1e-9])

        _pontas_positivos_apoios(barras, [a for a in apoios if a.nome not in apoios_emendados], ini, fim,
                                 par.positivo_apoio_interno, traspasse, md_positivo, comprimentos, avisos,
                                 [(ap, funda_esq, pv.cobrimento) for _a, _b, funda_esq, ap in degraus_do_fundo(ent, ini, fim)
                                  if ap is not None])

    def no_degrau_do_fundo() -> None:                 # D-2705
        interromper_no_degrau_do_fundo(
            barras, ent, pv, ini, fim, res.decalada, lambda f: lb(f, False),
            lambda ap, qtd, f: alem_da_face(ap, qtd, f, h) if as_comp_do_apoio(ap) > 0.0 else 0.0, avisos, comprimentos)

    no_degrau_do_fundo()

    # negativos de cada apoio
    # OBRA-3 R02, VP201 (Eng. Rodrigo, 09/12/2026): apoios na MESMA zona de Md < 0 (a protendida com o negativo corrido
    # de P9 a P103) davam uma barra longa idêntica por apoio, empilhadas em camadas (4 × 2 Ø10 iguais); a longa de um
    # apoio que já cobre a zona com área suficiente serve aos outros, só esticada até cobrir as ancoragens deles
    longas_da_zona: dict[tuple, BarraViga] = {}
    for apoio in apoios:
        sf = flex.get(f"Apoio {apoio.nome}")
        if sf is None:
            continue
        r = sf.resultado
        bwv, hv = (x * CM for x in ent.secao_apoio(apoio))              # D-411: a menor dos dois lados
        ramos_a = max([2] + [cortantes[x.indice].estribos.ramos for x in vaos
                             if x.apoio_esq is apoio or x.apoio_dir is apoio])
        nb, arr, m_rd, phi_v = armadura(sf, False, (bwv, hv), ramos_a)
        boa = fbd_boa(phi_v, True, hv)
        l_b = lb(phi_v, True, hv)
        n1 = nb if nb <= 2 else max(2, math.ceil(nb / 2))
        n1 = max(n1, min(nb, ramos_a))                # D-412: os vértices do estribo com as longas
        lados = (vao_do_lado(apoio, False), vao_do_lado(apoio, True))
        # VI.11z34 (D-2362): cada lado decalado com o aℓ do próprio vão (18.3.2.3.1: o ponto do diagrama anda o aℓ do
        # trecho dele), não o maior dos dois vãos (VigaCalc): o lado de cortante menor fica mais curto
        a_ls = [a_l[v.indice] if v is not None else None for v in lados]
        a_ls = [x if x is not None else max(y for y in a_ls if y is not None) for x in a_ls]
        trechos = [(n1, 0.0, _trecho_negativo_no_apoio(env.x, env.m_min, sf.s))]
        if nb > n1:
            cap = m_rd * n1 / nb
            t = _trecho(env.x, env.m_min, sf.s, cap, False)
            if t is None:                             # as longas já cobrem o apoio (mínima governando): todas longas
                trechos = [(nb, 0.0, trechos[0][2])]
            else:
                trechos.append((nb - n1, cap, t))
        for qtd, cap, t in trechos:
            pa, pb = t[0] - a_ls[0] - l_b, t[1] + a_ls[1] + l_b
            ganchos = [0.0, 0.0]
            for lado in (0, 1):
                if lados[lado] is None:               # lado de fora do apoio extremo: gancho calculado
                    a = ancoragem(f"{qtd} Ø{_b(phi_v)} (superior) em {apoio.nome}", fck_das_barras(ent, pv, True), phi_v, pv.fyk, boa,
                                  r.as_adotada, arr.area, apoio.largura * CM - c, hv - 2 * c, crit)
                    if cap == 0.0:
                        ancoragens.append(a)
                        if not a.ok and par.grampo_ancoragem and par.grampo_negativo and apoio.tipo == PILAR \
                                and apoio.continua:
                            # D-414 (exemplo V213 do escritório, 18/11/2026): o negativo mantém o gancho e ganha grampos
                            # horizontais para a parte de As que o gancho não ancora (hipótese conservadora: a fração
                            # (ℓb,nec − t + c − perna)/ℓb,nec de As, no mínimo 1 grampo)
                            pg = min(a.perna, hv - 2 * c)
                            falta = max(0.0, a.lb_nec - a.disponivel - pg) / a.lb_nec if a.lb_nec > 0 else 0.0
                            grampos_anc.append(_grampo_ancoragem(
                                apoio, lado == 1, r.as_adotada * falta, ini, fim, bwv, hv, c, phit, pv, par,
                                comprimentos, SUPERIOR, f"ancoragem do negativo insuficiente (ℓb,nec = "
                                f"{_n(a.lb_nec, 1)} cm; t − c = {_n(a.disponivel, 1)} cm)", fck_das_barras(ent, pv, True)))
                        elif not a.ok:
                            avisos.append(f"Ancoragem de {a.rotulo} insuficiente: ℓb,nec = {_n(a.lb_nec, 1)} cm.")
                    ganchos[lado] = min(a.perna, hv - 2 * c)
                    if lado == 0:
                        pa = ini
                    else:
                        pb = fim
                elif (lado == 0 and pa <= ini + 1e-6) or (lado == 1 and pb >= fim - 1e-6):
                    ganchos[lado] = perna_minima(phi_v, pv.fyk)          # ponta livre do balanço
            rot = "longo" if cap == 0.0 else "curto"
            zona = (round(t[0], 3), round(t[1], 3))
            ja = longas_da_zona.get(zona) if cap == 0.0 else None
            if ja is not None and ja.qtd * pm.area_barra(ja.phi) >= qtd * pm.area_barra(phi_v) - 1e-9 \
                    and ja.mrd_barra * ja.qtd >= m_rd * qtd / nb - 1e-9:
                novo = ja
                if max(pa, ini) < novo.s0:
                    novo = replace(novo, s0=max(pa, ini), gancho_e=ganchos[0])
                if min(pb, fim) > novo.s1:
                    novo = replace(novo, s1=min(pb, fim), gancho_d=ganchos[1])
                if novo is not ja:
                    barras[next(i for i, x in enumerate(barras) if x is ja)] = novo
                    longas_da_zona[zona] = novo
                comprimentos.append((f"{qtd} Ø{_b(phi_v)} superior, {apoio.nome} ({rot})",
                                     f"coberto por: {novo.descricao}", f"Md < 0 de {_n(t[0], 3)} a {_n(t[1], 3)} m"))
                continue
            b = barra(SUPERIOR, qtd, phi_v, pa, pb, ganchos[0], ganchos[1], f"negativo de {apoio.nome} ({rot})",
                      m_rd / nb)
            if cap == 0.0:
                longas_da_zona.setdefault(zona, b)
            crit_txt = "Md < 0" if cap == 0.0 else f"|Md| > {_n(cap)} kN·m (capacidade das longas)"
            comprimentos.append((f"{qtd} Ø{_b(phi_v)} superior, {apoio.nome} ({rot})",
                                 f"s = {_n(b.s0, 3)} a {_n(b.s1, 3)} m",
                                 f"{crit_txt} de {_n(t[0], 3)} a {_n(t[1], 3)} m; + aℓ = {_al_lados(a_ls)} + ℓb = "
                                 f"{_n(l_b * CM, 1)} cm"))
        if arr.ah < arr.ah_min - 1e-9:
            avisos.append(f"{apoio.nome}: espaçamento livre de {_n(arr.ah)} cm menor que ah,mín = "
                          f"{_n(arr.ah_min)} cm (18.3.2.2).")

    if pv.compatibilizacao:                           # D-3152: a mínima do apoio já dentro da longa do vizinho não se repete
        longas = [b for b in barras if b.face == SUPERIOR and b.papel == PRINCIPAL and b.descricao.endswith("(longo)")]
        for b in sorted(longas, key=lambda x: x.qtd * pm.area_barra(x.phi) * (x.s1 - x.s0)):
            outra = next((x for x in longas if x is not b and x.s0 <= b.s0 + 1e-6 and x.s1 >= b.s1 - 1e-6
                          and x.qtd * pm.area_barra(x.phi) >= b.qtd * pm.area_barra(b.phi) - 1e-9
                          and x.qtd * x.mrd_barra >= b.qtd * b.mrd_barra - 1e-9), None)
            if outra is not None:
                longas = [x for x in longas if x is not b]
                barras[:] = [x for x in barras if x is not b]
                comprimentos.append((f"{b.qtd} Ø{_b(b.phi)} superior, {b.descricao}", f"coberto por: {outra.descricao}",
                                     "viga de compatibilização (D-3152)"))

    # negativos no meio do vão, um por trecho (V.5, «Vão k (negativo)», «Vão k (negativo 2)», D-2707): todas as barras
    # onde Md < 0, deslocado de aℓ do vão, mais ℓb; nas pontas da viga, o gancho calculado no apoio extremo ou o mínimo
    # na ponta livre. Trechos cujas barras se encontrariam levam uma barra só, a do maior (a barra corrida do TQS), e
    # também quando ela pesa menos que o pedaço de porta-estribos entre as duas, com os traspasses, até 12 m. O trecho
    # já dentro da barra longa de um apoio, com a As dele, não leva outra
    lap = lb(par.phi_porta, True)                     # traspasse do porta-estribos
    negativos_do_vao: list[tuple] = []
    for v in vaos:
        grupos: list[list] = []                       # [pa, pb, início e fim de Md < 0, seção, sua armadura]
        for sf in (s for s in res.flexao if s.rotulo.startswith(f"Vão {v.indice} (negativo")):    # do maior ao menor
            arm_v = armadura(sf, False, tuple(x * CM for x in ent.secao_vao(v)), cortantes[v.indice].estribos.ramos)
            alem = a_l[v.indice] + lb(arm_v[3], True, ent.secao_vao(v)[1] * CM)
            t = _trecho(env.x, env.m_min, sf.s, 0.0, False)
            novo = [t[0] - alem, t[1] + alem, t[0], t[1], sf, arm_v]
            if any(b.face == SUPERIOR and b.mrd_barra > 0 and b.s0 <= max(novo[0], ini) + 1e-6
                   and b.s1 >= min(novo[1], fim) - 1e-6
                   and b.qtd * pm.area_barra(b.phi) >= sf.resultado.as_adotada - 0.005 for b in barras):
                continue
            for g in list(grupos):
                maior = max(g, novo, key=lambda x: x[4].resultado.as_adotada)
                vazio = max(novo[0] - g[1], g[0] - novo[1])
                if vazio >= 0.0 and (max(g[1], novo[1]) - min(g[0], novo[0]) > COMPRIMENTO_MAXIMO_CM / CM
                                     or vazio * maior[5][0] * pm.area_barra(maior[5][3])
                                     > (vazio + 2 * lap) * n_porta * pm.area_barra(par.phi_porta)):
                    continue
                grupos.remove(g)
                t0, t1 = min(g[2], novo[2]), max(g[3], novo[3])
                alem = a_l[v.indice] + lb(maior[5][3], True, ent.secao_vao(v)[1] * CM)      # com o ℓb da barra que fica
                novo = [t0 - alem, t1 + alem, t0, t1, *maior[4:]]
            grupos.append(novo)
        negativos_do_vao += [(v, *g) for g in grupos]
    for v, pa, pb, t0, t1, sf, (nb, arr, m_rd_v, phi_v) in negativos_do_vao:
        r = sf.resultado
        hv = ent.secao_vao(v)[1] * CM                                   # D-411
        boa, l_b, a_lk = fbd_boa(phi_v, True, hv), lb(phi_v, True, hv), a_l[v.indice]
        ganchos = [0.0, 0.0]
        for lado, extremo_ in ((0, pa <= ini + 1e-6), (1, pb >= fim - 1e-6)):
            if not extremo_:
                continue
            apoio = apoios[0] if lado == 0 else apoios[-1]
            no_apoio = (apoio.s0 <= ini + 1e-6) if lado == 0 else (apoio.s1 >= fim - 1e-6)
            if no_apoio:
                a = ancoragem(f"{nb} Ø{_b(phi_v)} (superior) em {apoio.nome}", fck_das_barras(ent, pv, True), phi_v, pv.fyk, boa, r.as_adotada,
                              arr.area, apoio.largura * CM - c, hv - 2 * c, crit)
                ancoragens.append(a)
                ganchos[lado] = min(a.perna, hv - 2 * c)
                if not a.ok:
                    avisos.append(f"Ancoragem de {a.rotulo} insuficiente: ℓb,nec = {_n(a.lb_nec, 1)} cm.")
            else:
                ganchos[lado] = perna_minima(phi_v, pv.fyk)
        b = barra(SUPERIOR, nb, phi_v, pa, pb, ganchos[0], ganchos[1], f"negativo do vão {v.indice} (longo)",
                  m_rd_v / nb)
        _tirar_negativo_repetido(barras, b, [a.nome for a in (v.apoio_esq, v.apoio_dir) if a is not None], comprimentos, ancoragens)
        comprimentos.append((f"{nb} Ø{_b(phi_v)} superior, vão {v.indice}", f"s = {_n(b.s0, 3)} a {_n(b.s1, 3)} m",
                             f"Md < 0 de {_n(t0, 3)} a {_n(t1, 3)} m; + aℓ = {_n(a_lk * CM, 1)} + ℓb = "
                             f"{_n(l_b * CM, 1)} cm"))

    # CAL.2 (D-1735, calibração do detalhamento contra o TQS, 11/12/2026): negativo longo escalonado
    if par.negativo_escalonado and par.bitolas_flexao:
        _escalonar_negativos(barras, res, par, lb, ancoragem_ponta, comprimentos, ancoragens)

    # porta-estribos em cima fora dos negativos longos, com traspasse ℓb
    # o As′ (V.6c3b) também segura os estribos: o porta-estribos só entra fora dele, com o mesmo traspasse
    cobertos = sorted((b.s0, b.s1) for b in barras
                      if b.face == SUPERIOR and b.qtd >= 2
                      and (b.descricao.endswith("(longo)") or b.papel == COMPRIMIDA))
    lacunas, sa = [], ini
    for x0, x1 in cobertos:
        if x0 > sa + 1e-6:
            lacunas.append((sa, x0))
        sa = max(sa, x1)
    if sa < fim - 1e-6:
        lacunas.append((sa, fim))
    for y0, y1 in lacunas:
        pa = y0 if y0 <= ini + 1e-6 else y0 - lap
        pb = y1 if y1 >= fim - 1e-6 else y1 + lap
        barra(SUPERIOR, n_porta, par.phi_porta, pa, pb, pm_porta if ponta(pa) else 0.0, pm_porta if ponta(pb) else 0.0,
              "porta-estribos (corridos)" if not cobertos else "porta-estribos", papel=PORTA)
    if cobertos and lacunas:
        comprimentos.append((f"{n_porta} Ø{_b(par.phi_porta)} porta-estribos", "fora dos negativos longos",
                             f"traspasse ℓb = {_n(lap * CM, 1)} cm com os negativos"))

    # torção (17.5.1.6 b; D-408): ΔAsl = (Asl/ue)·Δu em cada face. Em cima e embaixo, somado à armadura de flexão das
    # seções do vão e aos porta-estribos (resposta do Eng. Rodrigo, 18/11/2026: como no TQS); nas faces laterais, junto
    # com a pele (a maior das duas áreas por face, espaçamento ≤ 20 cm da pele, mais apertado que os 35 cm de 18.3.4)
    area_lateral = 0.0
    for trc in res.cortante:
        tor = trc.torcao
        if tor is None or trc.tsd < par.tsd_ruido:
            continue
        comprimentos.append((f"torção, vão {trc.vao}", "em cima e embaixo",
                             f"ΔAsl = (Asl/ue)·Δu = {_n(tor.asl_adotada, 4)}·{_n(tor.parede.lado_b, 1)} = "
                             f"{_n(tor.asl_face(True))} cm² por face (17.5.1.6 b), somado à flexão (D-408)"))
        area_lateral = max(area_lateral, tor.asl_face(False))
    # pele (17.3.5.2.3), com a torção das faces laterais
    # D-411: com variação de seção, a pele de cada vão pela altura dele, de face externa a face externa dos apoios
    if ent.secoes:
        trechos_pele = [(tuple(x * CM for x in ent.secao_vao(v)),
                         max(ini, v.apoio_esq.s0 if v.apoio_esq is not None else v.s0),
                         min(fim, v.apoio_dir.s1 if v.apoio_dir is not None else v.s1), f", vão {v.indice}")
                        for v in vaos]
    else:
        # pedido do Eng. Rodrigo (23/11/2026): a costela é quebrada nos apoios internos, com o traspasse centrado no eixo
        # do apoio (ℓ0 = ℓb da barra de pele, 9.4.2.4, em má aderência: HIPÓTESE CONSERVADORA da D-519)
        internos = [a for a in apoios if a.s0 > ini + 1e-6 and a.s1 < fim - 1e-6]
        lap_pele = _para_cima_5(lb(par.phi_pele, True) * CM) / CM if internos else 0.0
        trechos_pele, sa = [], ini
        for k, a in enumerate(internos):
            eixo = (a.s0 + a.s1) / 2
            trechos_pele.append(((bw, h), sa, eixo + lap_pele / 2, f", vão {k + 1}"))
            sa = eixo - lap_pele / 2
        trechos_pele.append(((bw, h), sa, fim, f", vão {len(internos) + 1}" if internos else ""))
    for (bwp, hp), p0, p1, sufixo in trechos_pele:
        area_pele = dt.armadura_pele(bwp, hp)
        area_face = max(area_pele or 0.0, area_lateral)
        if area_face <= 0.0:
            continue
        pele = dt.armar_pele(area_face, par.phi_pele, bwp, c, phit, c + 2.0, hp - c - 2.0)
        desc = "armadura de pele (as duas faces)" if area_lateral <= (area_pele or 0.0) else \
            "armadura de pele e torção (as duas faces)"
        barra(PELE, 2 * pele.n_face, pele.phi, p0, p1, 0.0, 0.0, desc + sufixo, papel=PELE)
        if area_lateral > 0.0 and (not sufixo or sufixo == ", vão 1"):
            comprimentos.append((f"{pele.n_face} Ø{_b(pele.phi)} por face lateral", "viga inteira",
                                 f"máx(pele {_n(area_pele or 0.0)}; torção ΔAsl {_n(area_lateral)}) cm² por face "
                                 "(17.3.5.2.3, 17.5.1.6 b)"))

    # largura variável (pedido do Eng. Rodrigo, 18/11/2026, exemplo V40 do escritório): o trecho mais largo que um
    # vizinho tem uma face sem continuidade; o canto dessa face recebe uma barra em cima e uma embaixo só no trecho,
    # com gancho a 90° nas duas pontas (ℓb,nec com α = 0,7 e As,calc = As,ef, 9.4.2.5; HIPÓTESE CONSERVADORA da D-415:
    # sem trecho reto além da mudança, a perna faz toda a ancoragem, limitada a h − 2c)
    for k, (sa, b_t, h_t) in enumerate(ent.secoes):
        sb = ent.secoes[k + 1][0] if k + 1 < len(ent.secoes) else ent.s_fim
        vizinhos = [ent.secoes[j][1] for j in (k - 1, k + 1) if 0 <= j < len(ent.secoes)]
        if not vizinhos or b_t <= max(vizinhos) + 1e-9:
            continue
        a0, a1 = max(sa, ini) + c / CM, min(sb, fim) - c / CM
        for face in (SUPERIOR, INFERIOR):
            aqui = [b for b in barras if b.face == face and b.papel == PRINCIPAL and b.s0 <= 0.5 * (a0 + a1) <= b.s1]
            phi_c = max((b.phi for b in aqui), default=par.phi_porta)
            an = ancoragem(f"canto do trecho {_n(b_t * CM, 0)}/{_n(h_t * CM, 0)}", fck_das_barras(ent, pv, face == SUPERIOR), phi_c, pv.fyk,
                           face != SUPERIOR, 1.0, 1.0, 0.0, h_t * CM - 2 * c, pv.crit)
            perna = min(an.perna, math.floor(h_t * CM - 2 * c - 2 * phit / 10.0))
            barra(face, 1, phi_c, a0, a1, perna, perna,
                  f"canto da face sem continuidade, trecho {_n(b_t * CM, 0)}/{_n(h_t * CM, 0)}", papel=CANTO)
            comprimentos.append((f"1 Ø{_b(phi_c)} canto {face}, trecho {_n(b_t * CM, 0)}/{_n(h_t * CM, 0)}",
                                 f"s = {_n(a0, 3)} a {_n(a1, 3)} m",
                                 f"perna = mín(ℓb,nec = {_n(an.lb_nec, 1)}; h − 2c − 2φt) cm (9.4.2.5, D-415)"))

    # V.6b: reforço onde a decalada ainda passa da capacidade (pico de sinal trocado, como gravidade e vento, e o
    # positivo no balanço): k barras a mais no ponto de maior falta, até o MRd do arranjo das n + k barras que passam
    # ali (17.2.2) chegar ao momento, no trecho descoberto mais ℓb para cada lado (18.3.2.3.1); nas pontas da viga, gancho calculado no
    # apoio extremo (As,calc = As,ef, a favor da segurança) ou o mínimo na ponta livre
    cap_fn = capacidade(res, par)
    fator_altura = _fator_da_altura(res)               # D-2705
    impostas = {**automaticas, **dict(par.bitolas_impostas)}       # D-1030: o reforço segue a φ escolhida da seção

    def phi_do_reforco(face: str, x: float) -> float | None:
        """D-726 (decisão do Eng. Rodrigo, 28/11/2026: seguir a bitola imposta): o reforço usa a φ imposta da seção do
        trecho; embaixo, a do vão que contém x; em cima, a do negativo do vão ou, sem ela, a do apoio mais perto.
        Sem imposição, None (D-1730: a bitola de menor área entre as `bitolas_flexao`, como a seção)."""
        if not impostas:
            return None
        v = next((v for v in vaos if v.s0 - 1e-6 <= x <= v.s1 + 1e-6), None)
        if face == INFERIOR:
            if v is None:                             # sobre o apoio: o vão mais perto (D-1030)
                v = min(vaos, key=lambda w: min(abs(x - w.s0), abs(x - w.s1)), default=None)
            return impostas.get(f"Vão {v.indice}") if v is not None else None
        if v is not None and f"Vão {v.indice} (negativo)" in impostas:
            return impostas[f"Vão {v.indice} (negativo)"]
        ap = min(apoios, key=lambda a: 0.0 if a.s0 <= x <= a.s1 else min(abs(x - a.s0), abs(x - a.s1)), default=None)
        return impostas.get(f"Apoio {ap.nome}") if ap is not None else None

    for _ in range(12):                               # no máximo 12 grupos de reforço
        novas = False
        for face, a, b, xp, mp, _ in descobertos(barras, res, par):
            topo = face == SUPERIOR
            lb_face = _lb_porta(res)                                            # D-2745
            lb_porta = lb_face if par.porta_na_capacidade else None             # D-1732
            n_ex = _n_equivalente(barras, face, xp, phi, lb_porta, lb_face, _zonas_do_positivo(barras, res, par),
                                  fator_altura)
            phi_fixa = phi_do_reforco(face, xp)
            # D-1730 (calibração do detalhamento, 10/12/2026): sem φ imposta ou escolhida na seção, o reforço escolhe
            # entre as `bitolas_flexao` a de menor área que cobre o momento (a regra da D-1030 para as seções); antes
            # ficava a `phi_long` (16 mm), que punha 2 ø16 onde 2 ø10 bastavam (positivo de balanço, OBRA-2)
            if phi_fixa is not None:
                cands = [phi_fixa]
            else:
                cands = [x for x in sorted(par.bitolas_flexao) if any(abs(x - y) < 1e-9 for y in par.bitolas)] or [phi]
            outros = outros_na_face(barras, face, xp, lb_porta)
            opcoes = []
            for phi_c in cands:
                por_c = pm.area_barra(phi_c) / pm.area_barra(phi)        # barras φ_r em barras φ_long (D-726)
                for kk in range(max(1, math.ceil(2 - n_ex - 1e-9)), 101):          # até não caberem mais barras
                    if par.fina_demais(phi_c, kk):                                    # D-1825
                        break
                    n_kk = n_ex + kk * por_c
                    if fator_altura is not None and not topo:       # D-2705: a barra nova conta no nível dela, e a área
                        nova_kk = BarraViga(face, kk, phi_c, max(ini, a - lb(phi_c, topo)), min(fim, b + lb(phi_c, topo)),
                                            0.0, 0.0, "", 1.0, PRINCIPAL)                # dela baixa a fração das outras
                        n_kk = kk * por_c * fator_altura([*barras, nova_kk], nova_kk, xp) + _n_equivalente(
                            barras, face, xp, phi, lb_porta, lb_face, _zonas_do_positivo(barras, res, par),
                            lambda bs, o, s, extra=nova_kk: fator_altura([*bs, extra], o, s))
                    mr_kk = _cap_equivalente(cap_fn, face, n_kk, outros, xp)
                    if mr_kk is None:                 # não cabem mais barras: fica o aviso de cobertura
                        break
                    if mr_kk >= mp * (1 + 1e-9):
                        opcoes.append((round(kk * pm.area_barra(phi_c), 6), -phi_c, kk, mr_kk, phi_c, por_c))
                        break
            if not opcoes:
                continue
            menor = min(opcoes)[0]
            perto = [o for o in opcoes if o[0] <= menor * (1.0 + par.folga_bitola_flexao) + 1e-9]
            _a, _p, k, mr, phi_r, por_barra = min(perto, key=lambda o: (o[2], o[0]))   # menos barras na folga (D-1030)
            l_b = lb(phi_r, topo)
            pa, pb = a - l_b, b + l_b
            ganchos = [0.0, 0.0]
            n_anc, n_av = len(ancoragens), len(avisos)        # D-1736: o que o reforço anota, se ele sair
            for lado, na_ponta in ((0, pa <= ini + 1e-6), (1, pb >= fim - 1e-6)):
                if not na_ponta:
                    continue
                apoio = apoios[0] if lado == 0 else apoios[-1]
                if (apoio.s0 <= ini + 1e-6) if lado == 0 else (apoio.s1 >= fim - 1e-6):
                    area = k * pm.area_barra(phi_r)
                    an = ancoragem(f"{k} Ø{_b(phi_r)} ({face}, reforço) em {apoio.nome}", fck_das_barras(ent, pv, topo), phi_r, pv.fyk,
                                   fbd_boa(phi_r, topo), area, area, apoio.largura * CM - c, h - 2 * c, crit)
                    ancoragens.append(an)
                    ganchos[lado] = min(an.perna, h - 2 * c)
                    if not an.ok:
                        avisos.append(f"Ancoragem de {an.rotulo} insuficiente: ℓb,nec = {_n(an.lb_nec, 1)} cm.")
                else:
                    ganchos[lado] = perna_minima(phi_r, pv.fyk)
            anc_r, av_r = ancoragens[n_anc:], avisos[n_av:]
            del ancoragens[n_anc:], avisos[n_av:]
            if par.porta_como_reforco and lb_porta is not None and \
                    _porta_como_reforco(barras, face, a, b, xp, mp, k * pm.area_barra(phi_r), pa <= ini + 1e-6,
                                        pb >= fim - 1e-6, ini, fim, apoios, pv, h, c, crit, topo, fbd_boa, cap_fn,
                                        res.parametros.phi_long, lb_porta, ancoragens, comprimentos, avisos,
                                        fator_altura, fck_das_barras(ent, pv, topo)):
                novas = True                          # D-1736: o porta-estribo ancorado faz o papel do reforço
                break
            antes = list(barras), len(ancoragens), len(avisos), len(comprimentos)
            ancoragens.extend(anc_r)
            avisos.extend(av_r)
            nova = barra(face, k, phi_r, pa, pb, ganchos[0], ganchos[1], f"reforço {face} em s = {_n(xp, 2)} m",
                         mr / (n_ex + k * por_barra) * por_barra)       # MRd por barra φ_r
            comprimentos.append((f"{k} Ø{_b(phi_r)} {face} (reforço)", f"s = {_n(nova.s0, 3)} a {_n(nova.s1, 3)} m",
                                 f"decalada {_n(mp)} kN·m de {_n(a, 3)} a {_n(b, 3)} m; {n_ex if isinstance(n_ex, int) else _n(n_ex, 2)} + {k} barras: "
                                 f"{_n(mr)} kN·m;"
                                 f" + ℓb = {_n(l_b * CM, 1)} cm"))
            no_degrau_do_fundo()
            if (ent.secoes or ent.desniveis) and not topo:
                # D-2705: cortado no degrau, o reforço pode repetir um que já está ali e não bastou: sai, e fica o aviso
                postas = [o for o in barras if not any(o is y for y in antes[0])]
                if all(any(replace(o, descricao=y.descricao, mrd_barra=y.mrd_barra) == y for y in antes[0]) for o in postas):
                    barras[:] = antes[0]
                    del ancoragens[antes[1]:], avisos[antes[2]:], comprimentos[antes[3]:]
                    continue
            novas = True
            break                                     # refaz a conferência com a barra nova
        if not novas:
            break

    if par.juntar_porta_estribos:                     # CAL.3 (D-1737)
        _juntar_porta(barras, comprimentos)
        _juntar_longos(barras, comprimentos, res, par, ate_12m=True)    # os longos que o porta-estribo ligava
    no_degrau_do_fundo()                              # a junção com o porta-estribo pode passar do degrau
    sem_comprimida: list[str] = []
    for apoio in apoios:                              # D-2621 e V.8f: a As′ embaixo, com as barras já nas pontas finais
        sf = flex.get(f"Apoio {apoio.nome}")
        if sf is None or not sf.resultado.armadura_dupla:
            continue
        comp, hv = as_comp_do_apoio(apoio), ent.secao_apoio(apoio)[1] * CM
        if comp <= 0.0:
            avisos.append(f"{apoio.nome}: o negativo pede armadura dupla (As′ = {_n(sf.resultado.as_comp)} cm²); confira se "
                          "as barras positivas que chegam ao apoio cobrem As′.")
            continue

        def lb_apoio(f: float, hv: float = hv) -> float:
            return lb(f, False, hv)
        # as faces do apoio que têm vão
        faces = [x for x, direita in ((apoio.s0, False), (apoio.s1, True)) if vao_do_lado(apoio, direita) is not None]
        for velha, nova in cobrir_comprimida(barras, ent, ini, fim, faces, comp, lb_apoio):
            comprimentos.append((f"{nova.qtd} Ø{_b(nova.phi)} inferior em {apoio.nome}",
                                 f"s = {_n(nova.s0, 3)} a {_n(nova.s1, 3)} m",
                                 f"ponta esticada {_n((nova.s1 - nova.s0 - velha.s1 + velha.s0) * CM, 0)} cm para a As′ ancorada nas "
                                 "duas faces do apoio (9.4.2.5; D-4554)"))
        tem = min((area_de_baixo_no_ponto(barras, x, lb_apoio) for x in faces), default=0.0)
        if tem >= comp - 1e-6:
            comprimentos.append((f"As′ embaixo em {apoio.nome}", f"{_n(tem)} cm² ≥ {_n(comp)} cm²",
                                 "barras de baixo ancoradas nas faces do apoio pela fração de ℓb (17.2.2, 9.4.2.5; "
                                 "D-2621)"))
        else:
            sem_comprimida.append(apoio.nome)
            avisos.append(f"{apoio.nome}: o negativo pede armadura dupla (As′ = {_n(comp)} cm²) e as barras de "
                          f"baixo ancoradas no apoio somam {_n(tem)} cm². Aumente a seção ou o apoio.")
    avisos += cobertura(barras, res, par)
    def as_no_degrau(s_d: float) -> float | None:
        """As exigida (cm²) na seção de cálculo do apoio onde fica o degrau (flexão + ΔAsl de torção, D-408)."""
        ap = next((a for a in apoios if a.s0 - 1e-3 <= s_d <= a.s1 + 1e-3), None)
        sf = flex.get(f"Apoio {ap.nome}") if ap is not None else None
        return None if sf is None else sf.resultado.as_adotada + delta_torcao(sf)

    barras = degraus_do_topo(barras, ent, pv, phit, ini, fim, avisos, comprimentos, ancoragens, as_no_degrau)

    # estribos de cada vão
    estribos = []
    pedacos = []
    for v in vaos:
        if v.balanco:
            s0, s1 = (ini, v.s1) if v.apoio_esq is None else (v.s0, fim)
        else:
            s0, s1 = v.s0, v.s1
        subs = getattr(cortantes[v.indice], "subtrechos", ())
        faixas = getattr(cortantes[v.indice], "faixas", ())
        if faixas and not subs:
            # CAL.4 (D-1821): um trecho de estribos por faixa de cortante do vão; as pontas ficam com as do vão
            for k, (a, b, _vsd, es) in enumerate(faixas):
                pedacos.append((v, s0 if k == 0 else a, s1 if k == len(faixas) - 1 else b, es, None))
            continue
        if not subs:
            pedacos.append((v, s0, s1, cortantes[v.indice].estribos, None))
            continue
        # mudança de seção no meio do vão (exemplo V40 do escritório, 18/11/2026): uma faixa de estribos por
        # trecho, com a seção e os estribos dele; as pontas do vão (balanço) ficam com as do vão
        for k, (a, b, bs, hs, es) in enumerate(subs):
            pedacos.append((v, s0 if k == 0 else a, s1 if k == len(subs) - 1 else b, es, (bs, hs)))
    for v, s0, s1, est, sec_sub in pedacos:
        trecho = (s1 - s0) * CM
        por_pos = max(1, est.ramos // 2)
        escolha = par.tipo_estribo
        quer_aberto = par.estribo_aberto if escolha == "Automático" else escolha == "Aberto"
        aberto = quer_aberto and _pode_abrir(res, cortantes[v.indice], s0, s1, v.indice, avisos)
        bwv, hv = (x * CM for x in (sec_sub or ent.secao_vao(v)))       # D-411: a seção do vão (ou do trecho)
        n_pos = math.ceil(trecho / est.s - 1e-9)
        tr = cortantes[v.indice]
        com_torcao = tr.torcao is not None and tr.tsd >= par.tsd_ruido
        # FR.3a (procedimento França 9074, D-1163): ação local na borda pede o estribo fechado, como a torção
        com_torcao = com_torcao or getattr(tr, "acao_local", None) is not None
        # FR.4c2 (procedimento França 9504, D-1167): o ramo que leva o negativo da laje de desnível, idem
        com_torcao = com_torcao or getattr(tr, "desnivel", None) is not None
        fechado = not aberto and (escolha == "Fechado" or (escolha != "Normal" and par.estribo_fechado_torcao
                                                            and com_torcao))
        if est.ramos == 6:                # D-406: 1 externo (toda a largura) + 2 internos iguais entrelaçados
            estribos.append(EstriboViga(v.indice, n_pos, est.phi, 6, est.s, bwv - 2 * c, hv - 2 * c,
                                        gancho_estribo(est.phi), s0, s1, aberto=aberto, papel="externo",
                                        fechado=fechado))
            estribos.append(EstriboViga(v.indice, 2 * n_pos, est.phi, 6, est.s,
                                        largura_estribo_interno(bwv - 2 * c, 6, est.phi), hv - 2 * c,
                                        gancho_estribo(est.phi), s0, s1, aberto=aberto, papel="interno"))
            continue
        quer_c = par.estribo_em_c if escolha == "Automático" else escolha == "Em C"
        em_c = quer_c and est.ramos == 2 and not aberto and not fechado and not com_torcao
        if quer_c and not em_c:
            avisos.append(f"Vão {v.indice}: estribo em C só com 2 ramos e sem torção (D-413); ficou o "
                          f"{'fechado' if fechado else 'normal'}.")
        estribos.append(EstriboViga(v.indice, n_pos * por_pos * (2 if em_c else 1), est.phi, est.ramos, est.s,
                                    largura_estribo(bwv - 2 * c, est.ramos, est.phi), hv - 2 * c,
                                    0.0 if em_c else gancho_estribo(est.phi), s0, s1, aberto=aberto,
                                    fechado=fechado, em_c=em_c))

    dob_cortante = _planos_no_desenho(res, ini, fim, avisos, comprimentos)

    barras = _juntar_iguais(barras)
    # pedido do Eng. Rodrigo (23/11/2026): nenhuma barra com mais de 12 m (COMPRIMENTO_MAXIMO_CM); a que passa é
    # emendada por traspasse (D-519): positivos, pele e porta-estribos sobre o eixo dos apoios internos, negativos no
    # meio dos vãos; sem apoio ou meio de vão que caiba, no ponto que deixa a peça com o máximo
    meios = sorted((v.s0 + v.s1) / 2 for v in vaos)
    eixos = sorted((a.s0 + a.s1) / 2 for a in apoios if a.s0 > ini + 1e-6 and a.s1 < fim - 1e-6)
    longas = []
    for b in barras:
        if b.comprimento <= COMPRIMENTO_MAXIMO_CM:
            longas.append(b)
            continue
        if b.papel in (PELE, PORTA):              # construtivas: ℓ0 = ℓb (como o porta-estribos com os negativos)
            l0 = lb(b.phi, b.face != INFERIOR)
        else:                                     # tracionadas: ℓ0t = α0t·ℓb,nec (9.5.2.2.1), todas na mesma seção
            l0 = max(ALFA_0T_TODAS * lb(b.phi, b.face != INFERIOR), 15.0 * b.phi / 1000.0, 0.20)
        l0 = _para_cima_5(l0 * CM) / CM
        pecas = emendar(b, l0, meios if b.face == SUPERIOR and b.papel != PORTA else eixos)
        longas += pecas
        avisos.append(f"{b.qtd} Ø{_b(b.phi)} {b.face} de {_n(b.s0, 2)} a {_n(b.s1, 2)} m com {b.comprimento} cm: "
                      f"emendada em {len(pecas)} peças com traspasse de {_n(l0 * CM, 0)} cm (máximo "
                      f"{COMPRIMENTO_MAXIMO_CM} cm; D-519).")
    barras = longas
    # V.6c4b2: a pele para no furo, e as barras acima e abaixo dele repõem a área cortada (D-2701)
    barras, pele_cortada = interromper_pele(barras, ent, c, phit) if ent.furos else (barras, {})
    if area_lateral > 0.0:
        avisos += [f"Furo {nome}: interrompe a armadura lateral de torção; reposta nas barras acima e abaixo do furo, "
                   "confira a torção no trecho." for nome in pele_cortada]
    aco_est = par.aco_estribo or ("50A" if phit in ferros.BITOLAS["50A"] else "60A")
    arm = ArmacaoViga(ent.nome or ent.viga_id, barras, estribos, ancoragens, comprimentos, avisos,
                      ACO_TABELA[pv.fyk], aco_est, dobradas_cortante=dob_cortante)
    arm.grampos_ancoragem = grampos_anc
    arm.pele_cortada = pele_cortada
    arm.sem_comprimida = tuple(sem_comprimida)
    arm.furos = _furos_armados(conferir_furos(res, arm, par), par, estribos, avisos, pele_cortada)
    arm.estribos = _interromper_estribos(arm.estribos, arm.furos)
    arm.numerar()
    return arm


@dataclass(frozen=True)
class _Construtivo:
    """Banzos do furo que dispensa a verificação (D-416): o reforço construtivo, sem esforço."""
    hs: float
    hi: float
    trecho_suspensao: float
    as_long: float = 0.0
    asw_sup: float = 0.0
    asw_inf: float = 0.0
    asw_suspensao: float = 0.0
    tracionado_embaixo: bool = True
    construtivo: bool = True


def _folga_da_dobrada(pontos, x0: float, x1: float, z0: float, z1: float, r: float) -> float:
    """cm, da polilinha (s em m, y em cm da face inferior) de uma barra dobrada ao retângulo do furo (z da face
    inferior), descontado o raio; negativa quando atravessa. Amostrada a cada 0,5 cm."""
    menor = math.inf
    for (sa, ya), (sb, yb) in zip(pontos, pontos[1:]):
        n = max(1, math.ceil(math.hypot((sb - sa) * CM, yb - ya) / 0.5))
        for i in range(n + 1):
            x, y = (sa + (sb - sa) * i / n) * CM, ya + (yb - ya) * i / n
            dx, dy = max(x0 - x, 0.0, x - x1), max(z0 - y, 0.0, y - z1)
            dentro = min(x - x0, x1 - x, y - z0, z1 - y)
            menor = min(menor, math.hypot(dx, dy) if dentro <= 0.0 else -dentro)
    return menor - r


def folgas_dos_furos(res: ResultadoViga, arm: ArmacaoViga, par: ParametrosArmacao) -> dict[str, float | None]:
    """V.6c4b2 (D-2700): cm, de cada furo à barra longitudinal mais próxima da armação (negativa: o furo corta a barra;
    inf: nenhuma barra passa ali), nas posições dos cortes da viga (`cortes`) nas bordas, no centro e onde uma barra
    começa ou termina dentro do furo. A pele fica fora (não tem posição própria: entra entre as camadas extremas). None
    quando as barras não formam arranjo."""
    ent = res.entrada
    if not arm.marcas:
        arm.numerar()
    saida: dict[str, float | None] = {}
    for f in ent.furos:
        s0, s1 = f.s - f.largura / 2.0, f.s + f.largura / 2.0
        xs = {s0, f.s, s1} | {x for b in arm.barras if b.face != PELE for x in (b.s0, b.s1) if s0 < x < s1}
        xs = [min(max(x, ent.s_inicio), ent.s_fim) for x in xs]
        so_furo = replace(res, entrada=replace(ent, cortes_extras=tuple((x, "F") for x in sorted(set(xs)))))
        aqui = [k for k in cortes(arm, so_furo, par) if k.secao == CORTE_PEDIDO]
        if any(k.avisos for k in aqui):
            saida[f.nome] = None
            continue
        folga = math.inf
        for k in aqui:
            z1 = k.h - f.topo * CM
            z0 = z1 - f.altura * CM
            for b in k.barras:
                r = b.phi / 20.0
                folga = min(folga, z0 - b.y - r if b.y < (z0 + z1) / 2.0 else b.y - r - z1)
        h = ent.secao(f.s)[1] * CM
        z1 = h - f.topo * CM
        for d in [*arm.dobradas_cortante, *arm.dobradas]:
            folga = min(folga, _folga_da_dobrada(d.pontos(), s0 * CM, s1 * CM, z1 - f.altura * CM, z1, d.phi / 20.0))
        saida[f.nome] = folga
    return saida


def conferir_furos(res: ResultadoViga, arm: ArmacaoViga, par: ParametrosArmacao) -> ResultadoViga:
    """V.6c4b2: o resultado com a alínea d) de 13.2.5.1 medida nas barras da armação (`furos.conferir`) e os avisos dos
    furos refeitos. Sem furos, o próprio `res`."""
    if not getattr(res, "furos", ()):
        return res
    verif = fur.conferir(res, folgas_dos_furos(res, arm, par))
    velhos = set(fur.avisos_dos_furos(res.furos))
    return replace(res, furos=verif,
                   avisos=tuple(a for a in res.avisos if a not in velhos) + fur.avisos_dos_furos(verif))


def refazer_furos(res: ResultadoViga, arm: ArmacaoViga, par: ParametrosArmacao) -> ResultadoViga:
    """V.6c4b2: depois das edições do editor (`juncao.aplicar`), a pele editada também para nos furos (D-2701), a alínea
    d) é medida nas barras editadas e as peças do reforço são refeitas, em `arm`. A favor da segurança, a área de pele
    reposta e a faixa de suspensão nunca ficam menores que as de antes da edição. Devolve o resultado conferido."""
    if not getattr(res, "furos", ()):
        return res
    pv = res.parametros
    arm.barras, cortada = interromper_pele(arm.barras, res.entrada, pv.cobrimento * CM, pv.phi_estribo)
    arm.pele_cortada = {k: max(cortada.get(k, 0.0), arm.pele_cortada.get(k, 0.0))
                        for k in {**arm.pele_cortada, **cortada}}
    arm.numerar()
    res = conferir_furos(res, arm, par)
    antes = {f.nome: f for f in arm.furos}
    novos = [replace(f, faixa=max(f.faixa, antes[f.nome].faixa)) if f.nome in antes else f
             for f in _furos_armados(res, par, arm.estribos, arm.avisos, arm.pele_cortada)]
    feitos = {f.nome for f in novos}
    arm.furos = novos + [f for f in arm.furos if f.nome not in feitos]
    arm.estribos = _interromper_estribos(arm.estribos, arm.furos)
    arm.numerar()
    return res


def _barras_do_banzo(par: ParametrosArmacao, pv, arm_f, tracionado: bool, reposta: float, boa: bool, fck: float
                     ) -> tuple[int, float, int]:
    """(n, φ, ancoragem em cm) das barras junto ao furo num banzo, por uma verificação (um sinal do momento). `reposta`:
    cm² de pele cortada a repor; `boa`: aderência da posição."""
    phi = par.phi_furo
    a1 = pm.area_barra(phi)
    as_nec = (arm_f.as_long if tracionado else 0.0) + reposta
    n = max(2, math.ceil(as_nec / a1 - 1e-9))
    # D-554 item 20: mais que `max_barras_banzo_furo` barras sobem para a bitola seguinte da lista, até caber
    maiores = sorted(x for x in par.bitolas if x > phi)
    while n > par.max_barras_banzo_furo and maiores:
        phi = maiores.pop(0)
        a1 = pm.area_barra(phi)
        n = max(2, math.ceil(as_nec / a1 - 1e-9))
    as_calc = as_nec if tracionado and not getattr(arm_f, "construtivo", False) else n * a1
    lbn = anc.lb_nec(fck, phi, min(1.0, as_calc / (n * a1)), 1.0, ACO_ANCORAGEM[pv.fyk], boa,
                     pv.crit.gama_c, pv.crit.gama_s) / 10.0
    lbn = math.ceil(lbn - 1e-6)
    if par.ancoragem_furo_50phi:          # FR.6b: 50φ em múltiplo de 5 cm, ≥ 40 cm, nunca abaixo do ℓb,nec
        lbn = max(lbn, 5 * math.ceil(50.0 * phi / 10.0 / 5.0 - 1e-6), 40)
    return n, phi, lbn


def _furos_armados(res: ResultadoViga, par: ParametrosArmacao, estribos: list, avisos: list,
                   pele_cortada: dict[str, float] | None = None) -> list[FuroArmado]:
    """V.6c4b2: as peças do reforço de cada furo que não dispensa a verificação (13.2.5.1), pelo modelo de dois banzos
    da V.6c4b1 (`furos.ArmaduraFuro`), no formato do exemplo V5 do escritório (18/11/2026). HIPÓTESES da D-416:
    - barras horizontais acima e abaixo do furo, φ `phi_furo`: no banzo tracionado n ≥ As,long/A1 (a camada junto à
      abertura), no comprimido 2 (construtivas); com o momento dos dois sinais os dois são tracionados, cada um na sua
      vez (P.12e5); cada barra passa ℓb,nec (9.4.2.5, As,calc/As,ef, α = 1) além das bordas;
    - estribos dos banzos, φ `phi_banzo_furo`, b × (h do banzo − 2c), n = máx(⌊a/s⌋ + 1; Asw·a/(2·A1)) com s ≤
      `s_banzo_furo`; furo com a < `banzo_furo_min` não leva (como o F11 do V5);
    - estribos de suspensão iguais aos da viga, n por lado = máx(1; Asw,susp/(2·A1)), numa faixa = `trecho_suspensao`
      de cada lado do furo; os estribos da viga ficam interrompidos no furo e nas faixas;
    - `pele_cortada` (cm² por furo, D-2701): a pele interrompida no furo soma metade em cada banzo."""
    ent, pv = res.entrada, res.parametros
    c = pv.cobrimento * CM
    saida = []
    for vf in getattr(res, "furos", ()):
        f = vf.furo
        a, hf = f.largura * CM, f.altura * CM
        bw, h = (x * CM for x in ent.secao(f.s))
        arm_f = vf.armadura
        if arm_f is None:
            if not par.reforcar_furo_dispensado:
                continue
            # reforço construtivo (D-416): sem esforço no banzo, As,long = 0, sem estribos de banzo calculados
            hs0 = f.topo * CM
            arm_f = _Construtivo(hs=hs0, hi=h - hs0 - hf, trecho_suspensao=max(min(hs0, h - hs0 - hf), 10.0))
        hs, hi = arm_f.hs, arm_f.hi
        # o estribo da viga que passa no furo ou, com eles já interrompidos (armação editada), o mais perto
        est_viga = min((e for e in estribos if not e.suspensao), default=None,
                       key=lambda e: max(e.s0 - f.s, f.s - e.s1, 0.0))
        phit = est_viga.phi if est_viga else pv.phi_estribo
        pecas = []
        reposta = (pele_cortada or {}).get(f.nome, 0.0) / 2.0          # cm², em cada banzo
        # P.12e5: com o momento dos dois sinais, cada banzo leva as barras da verificação que pede mais área, com a maior
        # das ancoragens; os estribos, os da que pede mais
        verificacoes = vf.armaduras or (arm_f,)
        for papel, y_barra in (("sup", h - hs), ("inf", hi)):
            opcoes = [_barras_do_banzo(par, pv, v, v.tracionado_embaixo == (papel == "inf"), reposta,
                                       boa_aderencia(y_barra, h), fck_das_barras(res.entrada, pv, papel == "sup")) for v in verificacoes]
            n, phi, _lbn = max(opcoes, key=lambda o: o[0] * pm.area_barra(o[1]))
            lbn = max(o[2] for o in opcoes)
            pecas.append(PecaFuro(f.nome, papel, "barra", n, phi, reto=a + 2 * lbn, ancoragem=lbn))
        a1b = pm.area_barra(par.phi_banzo_furo)
        for papel, hb, asw, calc, cabe in (
                ("sup", hs, max(v.asw_sup for v in verificacoes),
                 max(getattr(v, "asw_sup_calc", 0.0) for v in verificacoes), getattr(arm_f, "estribo_sup", True)),
                ("inf", hi, max(v.asw_inf for v in verificacoes),
                 max(getattr(v, "asw_inf_calc", 0.0) for v in verificacoes), getattr(arm_f, "estribo_inf", True))):
            # FR.6a: o furo calculado segue só a marca do dimensionamento (a cortante dele já foi para o outro banzo); o
            # reforço construtivo do furo que dispensa usa o limite dos parâmetros da armação
            if not cabe if not getattr(arm_f, "construtivo", False) else not fur.cabe_estribo(
                    hb, c, par.estribo_banzo_furo_min):
                continue
            if par.estribos_banzo_pela_largura:
                # FR.6b (procedimento França 9452): mínimo pela largura a + 2c e o Asw calculado no comprimento do furo,
                # dispensado abaixo de `dispensa_asw_banzo_furo`
                n_min = max((k for lim, k in par.estribos_banzo_largura if a + 2 * c > lim + 1e-9), default=0)
                tot = calc * a / 100.0
                n_calc = 0 if tot < par.dispensa_asw_banzo_furo - 1e-9 else math.ceil(tot / (2 * a1b) - 1e-9)
                n = max(n_min, n_calc)
            elif a >= par.banzo_furo_min - 1e-9:
                n = max(math.floor(a / par.s_banzo_furo + 1e-9) + 1, math.ceil(asw * a / 100.0 / (2 * a1b) - 1e-9))
            else:
                n = 0
            if n:
                pecas.append(PecaFuro(f.nome, papel, "estribo", n, par.phi_banzo_furo, b=bw - 2 * c,
                                      h=math.floor(hb - 2 * c + 1e-6), gancho=gancho_estribo(par.phi_banzo_furo)))
        b_e = est_viga.b if est_viga else bw - 2 * c
        h_e = est_viga.h if est_viga else h - 2 * c
        # FR.6b (procedimento França 9452; 18.3.3.2): bw acima do limite, suspensão de 4 ramos = 2 estribos entrelaçados
        # por posição, cada um da largura do D-406 (`largura_estribo`)
        ramos = 4 if 0 < par.suspensao_quatro_ramos_bw < bw - 1e-9 else 2
        if ramos == 4:
            b_e = largura_estribo(bw - 2 * c, 4, phit)
        n_s = max(1, math.ceil(arm_f.asw_suspensao / (ramos * pm.area_barra(phit)) - 1e-9))
        pecas.append(PecaFuro(f.nome, "suspensao", "estribo", 2 * n_s * (ramos // 2), phit, b=b_e, h=h_e,
                              gancho=gancho_estribo(phit), ramos=ramos))
        saida.append(FuroArmado(f.nome, f.s, a, hf, f.topo * CM, f.circular, hs, hi, arm_f.trecho_suspensao,
                                tuple(pecas)))
    return saida


def _interromper_estribos(estribos: list, furos: list) -> list:
    """Os estribos da viga param no furo e nas faixas de suspensão (exemplo V5 do escritório: a faixa «N5 C/22» se
    divide em volta de cada furo); cada pedaço recontado pelo espaçamento dele."""
    if not furos:
        return estribos
    saida = []
    for e in estribos:
        pedacos = [(e.s0, e.s1)]
        if not e.suspensao:
            for f in furos:
                r0, r1 = f.regiao
                novos = []
                for a, b in pedacos:
                    if r1 <= a or r0 >= b:
                        novos.append((a, b))
                        continue
                    if r0 > a:
                        novos.append((a, r0))
                    if r1 < b:
                        novos.append((r1, b))
                pedacos = novos
        if pedacos == [(e.s0, e.s1)]:
            saida.append(e)
            continue
        n_velho = max(1, math.ceil((e.s1 - e.s0) * CM / e.s - 1e-9))
        por_pos = max(1, e.qtd // n_velho)
        for a, b in pedacos:
            if (b - a) * CM < 1.0:
                continue
            n = max(1, math.ceil((b - a) * CM / e.s - 1e-9))
            saida.append(dataclasses.replace(e, qtd=n * por_pos, s0=a, s1=b))
    return saida


def _planos_no_desenho(res: ResultadoViga, ini: float, fim: float, avisos: list, comprimentos: list
                       ) -> list[DobradaCortante]:
    """V.6c3c: as peças dos planos de barras dobradas da cortante (`TrechoCortante.planos`, D47 do VigaCalc,
    `dobradas_no_desenho`): o meio do trecho inclinado do plano i a (i + 1/2)·s da face, a dobra de cima do lado do
    apoio, nas camadas de cima e de baixo (c + φt + φ/2). Trechos retos com o ℓb básico (9.4.2.4) com a aderência da
    posição (9.3.1), a favor da segurança (As,calc/As,ef = 1). Na ponta da viga, o reto de cima que não cabe termina
    em gancho a 90° de perna mínima (9.4.2.3), e o próprio trecho reto tem de chegar a ℓb,nec (18.3.3.3.1): α = 0,7
    só com cobrimento lateral c + φt ≥ 3φ (9.4.2.5), senão α = 1; a perna do gancho não conta. Se não chega, aviso.
    """
    pv = res.parametros
    saida = []
    for t in res.cortante:
        h = res.entrada.secao_vao(next(v for v in res.entrada.vaos if v.indice == t.vao))[1] * CM     # D-411
        dob = t.dobradas
        if dob is None or not t.planos:
            continue
        y_inf = pv.cobrimento * CM + pv.phi_estribo / 10.0 + dob.phi / 20.0
        y_sup = h - y_inf
        z = y_sup - y_inf
        delta = z / math.tan(math.radians(dob.alpha)) / CM                  # m, projeção do inclinado
        lb_sup = lb_cm(fck_das_barras(res.entrada, pv, True), dob.phi, pv.fyk, boa_aderencia(y_sup, h), pv.crit)
        lb_inf = lb_cm(pv.fck, dob.phi, pv.fyk, boa_aderencia(y_inf, h), pv.crit)
        lateral = pv.cobrimento * CM + pv.phi_estribo / 10.0                  # cm, cobrimento no plano normal
        alfa = 0.7 if lateral >= 3.0 * dob.phi / 10.0 - 1e-9 else 1.0          # 9.4.2.5
        nec_gancho = max(alfa * lb_sup, 0.3 * lb_sup, 10.0 * dob.phi / 10.0, 10.0)
        rotulo_alfa = ("α = 0,7 com gancho" if alfa < 1.0 else
                       f"α = 1: cobrimento lateral {_n(lateral, 1)} cm < 3φ = {_n(3.0 * dob.phi / 10.0, 2)} cm")
        vao = next(v for v in res.entrada.vaos if v.indice == t.vao)
        for p in t.planos:
            face = vao.s0 if p.lado == 1 else vao.s1
            for i in range(p.planos):
                xc = face + p.lado * (i + 0.5) * dob.s / CM
                s_sup, s_inf = xc - p.lado * delta / 2.0, xc + p.lado * delta / 2.0
                disp = (s_sup - ini) * CM if p.lado == 1 else (fim - s_sup) * CM
                reto_sup, gancho = lb_sup, 0.0
                if disp < lb_sup - 1e-6:
                    reto_sup = max(math.floor(disp + 1e-6), 0)
                    gancho = min(perna_minima(dob.phi, pv.fyk), math.floor(z))
                    if reto_sup < nec_gancho - 1e-6:
                        avisos.append(f"Barras dobradas junto a {p.apoio}: o plano {i + 1} tem {_n(reto_sup, 0)} cm "
                                      f"retos até a ponta, menos que ℓb,nec = {_n(nec_gancho, 1)} cm "
                                      f"({rotulo_alfa}; 18.3.3.3.1, 9.4.2.5); use barras mais finas "
                                      "ou desligue as dobradas.")
                disp_inf = (fim - s_inf) * CM if p.lado == 1 else (s_inf - ini) * CM
                reto_inf = min(lb_inf, max(math.floor(disp_inf + 1e-6), 0))
                saida.append(DobradaCortante(dob.n, dob.phi, dob.alpha, s_sup, s_inf, y_sup, y_inf, reto_sup,
                                             reto_inf, gancho, p.apoio))
            if p.planos:
                comprimentos.append((f"{p.planos} planos de {dob.n} Ø{_b(dob.phi)} dobradas junto a {p.apoio}",
                                     f"a cada {_n(dob.s, 1)} cm, até {_n(p.alcance, 2)} m da face",
                                     f"Vsb aproveitado {_n(dob.vsb_util, 1)} kN (≤ 60 % de Vsw, 17.4.1.1.3); "
                                     f"estribos e concreto resistem {_n(p.v_estribos, 1)} kN além dos planos"))
    return saida


# ---------------------------------------------------------------- V.6c1: suspensão (D-293)


TENSAO_DOBRADA = 0.70                 # 17.4.2.2: fywd ≤ 0,7·fyd nas barras dobradas (D-294: vale também na suspensão)
FYWD_MAX = 43.5                       # kN/cm², fywd ≤ 435 MPa (17.4.2.2)
S_MIN_PRATICO = 7.0                   # cm, critério prático (passagem do vibrador; o mesmo da calculadora.py), não normativo


@dataclass(frozen=True)
class CargaIndireta:
    """Viga apoiada nesta (apoio indireto): reação de cálculo e seção da viga que chega. Medidas em m, Rd em kN."""
    nome: str
    s: float                          # m, eixo da viga apoiada ao longo desta
    rd: float                         # kN, reação de cálculo da viga apoiada
    bw: float                         # m, largura da viga apoiada
    h: float                          # m, altura da viga apoiada


def _na_face(arm: ArmacaoViga, face: str, x: float) -> tuple[int, float]:
    """(n, maior φ) das barras da face que passam em x, inclusive as dobradas já postas (trecho de baixo na face
    inferior, trechos de cima na superior)."""
    pecas = [(b.qtd, b.phi) for b in arm.barras if b.face == face and b.s0 - 1e-6 <= x <= b.s1 + 1e-6]
    pecas += [(d.qtd, d.phi) for d in arm.dobradas if _dobrada_na_face(d, face, x)]
    return sum(q for q, _ in pecas), max((f for _, f in pecas), default=0.0)


def _n_camadas(n: int, phi: float, bw: float, c: float, phi_t: float, brita: float,
               vibrador: float = 0.0) -> int | None:
    if n <= 0:
        return 0
    try:
        return dt.arranjar(n, phi, bw, c, phi_t, brita, vibrador).camadas
    except dt.ErroDetalhamento:
        return None


def _dobradas_que_cabem(arm: ArmacaoViga, pontos: dict[str, list[float]], phi: float, bw: float, c: float,
                        phi_t: float, brita: float, n_max: int, par: "ParametrosArmacao | None" = None) -> int:
    """Quantas barras dobradas de φ entram na 1ª camada de cada face junto com as que já passam em cada ponto (D-294):
    a face tem de continuar com uma camada só, para a dobrada ficar no y da 1ª camada (o da `DobradaViga`) e as
    longitudinais não mudarem de lugar (o d e o MRd da flexão ficam os mesmos). Face já com 2 camadas: nenhuma."""
    k = 0
    while k < n_max:
        for face, xs in pontos.items():
            for x in xs:
                n, f = _na_face(arm, face, x)
                if _n_camadas(n + k + 1, max(f, phi), bw, c, phi_t, brita,
                              par.vibrador_na(face) if par else 0.0) != 1:
                    return k
        k += 1
    return k


def suspender(arm: ArmacaoViga, res: ResultadoViga, cargas: list[CargaIndireta],
              par: ParametrosArmacao = ParametrosArmacao()) -> list[EstriboViga | DobradaViga | GrampoViga]:
    """Armadura de suspensão (18.3.6) para cada viga apoiada nesta.

    Hipótese conservadora (D-293): a reação inteira é suspensa, sem a redução pela posição relativa das vigas.

    Grampos em U (padrão, `suspensao_grampo`; D-405, como no TQS e nos exemplos do escritório): As,susp = Rd/fywd
    (fywd = mín(fyd; 435 MPa), 17.4.2.2), cada grampo suspende pelas duas pernas 2·A1; n = ⌈As,susp/(2·A1)⌉ grampos
    de φ `phi_grampo` na mesma zona dos estribos (abaixo), somados aos estribos da cortante.

    Barras dobradas (V.6c3a, preferência do Eng. Rodrigo na D-293; geometria e tensão na D-294, hipóteses
    conservadoras): cavaletes de φ `phi_long` na 1ª camada das duas faces com o trecho de baixo sob a viga apoiada (largura bw dela), inclinados
    de α (45°) até a face de cima e ancorados ali com ℓb básico (9.4.2.4, aderência da posição de cima, 9.3.1) além da
    dobra. Cada barra suspende pelos dois trechos inclinados 2·A1·sen α·fywd, com fywd = mín(0,7·fyd; 435 MPa), o
    limite das barras dobradas da cortante (17.4.2.2). Entram quantas couberem na 1ª camada das faces de baixo e de
    cima (com as barras que já passam ali, sem passar a 2 camadas) e com a peça inteira dentro da viga; o que faltar vai para
    estribos.

    Estribos: As,susp = Rd/fywd (fywd ≤ 435 MPa, 17.4.2.2), fechados de 2 ramos com a bitola dos estribos do vão
    (cada um suspende 2·A1), somados aos da cortante, na zona de largura h da viga que recebe, h/2 de cada lado do
    eixo da viga apoiada (Figura 18.4; D-293, 18/11/2026), limitada às faces dos apoios. Acrescenta as peças a `arm` (mesma marca das de mesma
    forma) e renumera."""
    from estructo.vigas import cortante as ct
    ent, pv = res.entrada, res.parametros
    fyd = ct.fywd(pv.fywk, pv.crit)                                     # kN/cm²
    novos: list[EstriboViga | DobradaViga] = []
    c = pv.cobrimento
    ini, fim = ent.s_inicio + c, ent.s_fim - c
    bw, h, c_cm = ent.b * CM, ent.h * CM, c * CM
    for cg in cargas:
        if cg.rd <= 0:
            arm.avisos.append(f"{cg.nome}: reação de cálculo {_n(cg.rd, 1)} kN não puxa {arm.viga} para baixo; sem "
                              "suspensão (confira a ancoragem da viga apoiada).")
            continue
        if not ini - 1e-9 <= cg.s <= fim + 1e-9:
            arm.avisos.append(f"{cg.nome} chega fora de {arm.viga} (s = {_n(cg.s)} m): sem suspensão.")
            continue
        vao = next((v for v in ent.vaos if v.s0 - 1e-9 <= cg.s <= v.s1 + 1e-9), None)
        if vao is None:
            arm.avisos.append(f"{cg.nome} chega sobre um apoio de {arm.viga} (s = {_n(cg.s)} m): sem suspensão.")
            continue
        base = next(e for e in arm.estribos if e.vao == vao.indice and not e.suspensao)
        bw, h = (x * CM for x in ent.secao_vao(vao))                    # D-411: a seção do vão que recebe
        if base.ramos > 2 and not base.papel:
            # 4 ramos: cada estribo entrelaçado tem 2/3 da largura (`largura_estribo`); a suspensão abraça a face toda
            base = dataclasses.replace(base, b=bw - 2.0 * c_cm)
        resto = cg.rd                                                   # kN que ficam para os estribos
        # zona: h da viga que recebe, h/2 de cada lado do eixo da apoiada (Figura 18.4 da emenda de 2026; decisão do
        # Eng. Rodrigo de 18/11/2026 na D-293, substitui a zona bw + h da apoiada), cortada nas faces e nas pontas
        meia = h / CM / 2.0
        s0, s1 = max(cg.s - meia, vao.s0, ini), min(cg.s + meia, vao.s1, fim)
        zona = (s1 - s0) * CM                                           # cm
        arm.apoiadas.append(cg)                                         # projeção da apoiada no desenho
        if par.suspensao_grampo:
            g = _grampos(arm, base, cg, par, fyd, s0, s1, res.parametros.fyk)
            novos.append(g)
            if 1.0 / (1.0 / base.s + g.qtd / zona) < S_MIN_PRATICO:
                arm.avisos.append(f"Suspensão de {cg.nome}: com os estribos da cortante, os grampos ficam a menos de "
                                  f"{_n(S_MIN_PRATICO, 0)} cm das peças vizinhas, pouco para a passagem do vibrador: "
                                  "aumente a bitola dos grampos ou a seção da viga.")
            continue
        if par.suspensao_dobrada:
            resto = _suspender_dobradas(arm, res, cg, par, ini, fim, bw, h, c_cm, novos)
            if resto <= 1e-9:
                continue
        as_susp = resto / fyd                                           # cm²
        n = math.ceil(as_susp / (2.0 * pm.area_barra(base.phi)) - 1e-9)
        est = dataclasses.replace(base, qtd=n, ramos=2, s=round(zona / n, 1), s0=s0, s1=s1, suspensao=cg.nome)
        arm.estribos.append(est)
        novos.append(est)
        parte = "" if resto == cg.rd else f" (o que as dobradas não levam: {_n(resto, 1)} de {_n(cg.rd, 1)} kN)"
        arm.comprimentos.append((f"{n} Ø{_b(base.phi)} suspensão de {cg.nome}", f"s = {_n(s0, 3)} a {_n(s1, 3)} m",
                                 f"As,susp = Rd/fywd = {_n(resto, 1)}/{_n(fyd)} = {_n(as_susp)} cm² (D-293){parte}"))
        # espaçamento resultante com os estribos da cortante que já estão na zona (s da cortante e n na zona)
        s_tot = 1.0 / (1.0 / base.s + n / zona)
        if s_tot < S_MIN_PRATICO:
            arm.avisos.append(f"Suspensão de {cg.nome}: com os estribos da cortante, o espaçamento fica em "
                              f"{_n(s_tot, 1)} cm, menos que {_n(S_MIN_PRATICO, 0)} cm para a passagem do vibrador: "
                              + ("aumente a bitola dos estribos ou a seção da viga." if par.suspensao_dobrada else
                                 "aumente a bitola dos estribos ou use barras dobradas de suspensão."))
    arm.numerar()
    return novos


def _grampos(arm: ArmacaoViga, base: EstriboViga, cg: CargaIndireta, par: ParametrosArmacao, fyd: float,
             s0: float, s1: float, fyk: float = 500.0) -> GrampoViga:
    """Grampos em U de suspensão de `cg` (D-405): As,susp = Rd/fywd (17.4.2.2), 2 pernas por grampo. Fundo por dentro
    do estribo (largura externa do estribo − 2φt) e pernas até a face de cima do estribo (altura externa − φt), em cm
    inteiros para baixo, para caber. Dobra a 90° na ponta de cada perna (pedido do Eng. Rodrigo, 18/11/2026) com a
    perna mínima do gancho, 8φ + D/2 + φ (9.4.2.3, `perna_minima`)."""
    as_susp = cg.rd / fyd                                               # cm²
    phi_t = base.phi / 10.0                                             # cm

    def grampo(phi_: float) -> GrampoViga:
        n_ = math.ceil(as_susp / (2.0 * pm.area_barra(phi_)) - 1e-9)
        return GrampoViga(n_, phi_, s0, s1, math.floor(base.b - 2.0 * phi_t + 1e-6),
                          math.floor(base.h - phi_t + 1e-6), cg.nome, perna_minima(phi_, fyk))
    g = grampo(par.phi_grampo)
    if par.grampo_mais_leve:
        # D-2002: a bitola de menor peso (n·A1·C), de φ do estribo até `phi_grampo`, que deixa o espaçamento com os
        # estribos da cortante na zona ≥ `S_MIN_PRATICO` (vibrador); no empate, menos peças
        zona = (s1 - s0) * CM
        opcoes = [x for x in (grampo(p_) for p_ in par.bitolas_grampo
                              if base.phi - 1e-9 <= p_ <= par.phi_grampo + 1e-9)
                  if zona <= 0 or 1.0 / (1.0 / base.s + x.qtd / zona) >= S_MIN_PRATICO - 1e-9]
        if opcoes:
            g = min(opcoes, key=lambda x: (round(x.qtd * pm.area_barra(x.phi) * x.comprimento, 6), x.qtd))
    n, phi = g.qtd, g.phi
    arm.grampos.append(g)
    arm.comprimentos.append((f"{n} Ø{_b(phi)} grampos de suspensão de {cg.nome}", f"s = {_n(s0, 3)} a {_n(s1, 3)} m",
                             f"As,susp = Rd/fywd = {_n(cg.rd, 1)}/{_n(fyd)} = {_n(as_susp)} cm²; "
                             f"n = ⌈As,susp/(2·{_n(pm.area_barra(phi), 3)})⌉ = {n} (D-293, D-405)"))
    return g


def _suspender_dobradas(arm: ArmacaoViga, res: ResultadoViga, cg: CargaIndireta, par: ParametrosArmacao,
                        ini: float, fim: float, bw: float, h: float, c: float, novos: list) -> float:
    """Põe as barras dobradas de suspensão de `cg` que couberem (D-294) e devolve a reação (kN) que fica para os
    estribos."""
    pv = res.parametros
    phi, alpha = pv.phi_long, par.alpha_dobra
    y_inf = c + pv.phi_estribo / 10.0 + phi / 20.0                      # cm, eixo da 1ª camada de baixo
    y_sup = h - y_inf                                                   # cm, eixo da 1ª camada de cima
    lb = lb_cm(fck_das_barras(res.entrada, pv, True), phi, pv.fyk, boa_aderencia(y_sup, h), pv.crit)  # cm, ℓb básico (9.4.2.4)
    molde = DobradaViga(1, phi, alpha, cg.s, cg.bw * CM, lb, y_inf, y_sup, cg.nome)
    fywd_dob = min(TENSAO_DOBRADA * pv.fyk / pv.crit.gama_s / 10.0, FYWD_MAX)   # kN/cm² (17.4.2.2)
    f1 = 2.0 * pm.area_barra(phi) * math.sin(math.radians(alpha)) * fywd_dob    # kN por barra (dois trechos)
    n_nec = math.ceil(cg.rd / f1 - 1e-9)
    if molde.s0 < ini - 1e-9 or molde.s1 > fim + 1e-9:
        arm.comprimentos.append((f"Suspensão de {cg.nome}", "barras dobradas",
                                 f"a peça ({_n(molde.s0, 3)} a {_n(molde.s1, 3)} m) sai da viga: só estribos (D-294)"))
        return cg.rd
    a, b = molde.reto_inf / 2.0 / CM, (molde.reto_inf / 2.0 + molde.projecao) / CM
    pontos = {INFERIOR: [cg.s - a, cg.s, cg.s + a],
              SUPERIOR: [molde.s0, (molde.s0 + cg.s - b) / 2.0, cg.s - b, cg.s + b, (cg.s + b + molde.s1) / 2.0,
                         molde.s1]}
    n = _dobradas_que_cabem(arm, pontos, phi, bw, c, pv.phi_estribo, par.brita, n_nec, par)
    if n == 0:
        arm.comprimentos.append((f"Suspensão de {cg.nome}", "barras dobradas",
                                 "não cabem na 1ª camada junto às barras que passam ali: só estribos (D-294)"))
        return cg.rd
    dob = dataclasses.replace(molde, qtd=n)
    arm.dobradas.append(dob)
    novos.append(dob)
    arm.comprimentos.append((f"{n} Ø{_b(phi)} dobradas de suspensão de {cg.nome}",
                             f"s = {_n(dob.s0, 3)} a {_n(dob.s1, 3)} m",
                             f"2·A1·sen {alpha:g}°·fywd = 2·{_n(pm.area_barra(phi), 3)}·{_n(math.sin(math.radians(alpha)), 4)}"
                             f"·{_n(fywd_dob)} = {_n(f1, 1)} kN por barra, fywd = mín(0,7·fyd; 43,5) (17.4.2.2, "
                             f"D-294); ℓb = {_n(lb, 1)} cm além da dobra de cima"))
    return max(cg.rd - n * f1, 0.0)


# ---------------------------------------------------------------- V.6c2: cortes da seção para o desenho


@dataclass(frozen=True)
class BarraNoCorte:
    marca: int
    x: float                          # cm, da face esquerda da alma
    y: float                          # cm, da face inferior
    phi: float                        # mm


@dataclass(frozen=True)
class CorteSecao:
    rotulo: str                       # «A-A», «B-B», ...
    secao: str                        # a seção de cálculo do V.5 («Vão 1», «Apoio P2»)
    s: float                          # m
    bw: float                         # cm
    h: float                          # cm
    barras: tuple[BarraNoCorte, ...]
    estribo: int | None               # marca do estribo do vão (None: dentro de um apoio sem estribo)
    pele: int | None                  # marca da armadura de pele (as posições da pele entram com a V.7)
    avisos: tuple[str, ...] = ()
    # VT.1b: lajes encostadas na viga em s ((lado, topo, espessura), ...) em cm, como em `VigaEntrada.lajes_em`
    lajes: tuple = ()


CORTE_PEDIDO = "Corte pedido"


def _ordem_cantos(arr: dt.Arranjo) -> list[int]:
    """Índices das posições do arranjo: os dois cantos da 1ª camada primeiro (são os que seguram o estribo), depois o
    resto na ordem do arranjo."""
    k = arr.por_camada[0] if arr.por_camada else 0
    cantos = [0, k - 1] if k >= 2 else list(range(k))
    return cantos + [i for i in range(len(arr.barras)) if i not in cantos]


def _extras_simetricos(n: int, vaos: int) -> list[int]:
    """Barras a mais em cada vão entre ramos, com o arranjo simétrico sempre que possível (pedido do Eng. Rodrigo,
    18/11/2026): a mesma quantidade em todos os vãos, a sobra ímpar no vão do meio e os pares nos vãos simétricos,
    do meio para fora. Só quando não há arranjo simétrico (sobra ímpar com número par de vãos) uma fica à esquerda
    do meio."""
    cont = [n // vaos] * vaos
    r = n % vaos
    meio = vaos // 2
    if r % 2 == 1:
        cont[meio if vaos % 2 == 1 else meio - 1] += 1
        r -= 1
    d = 1 if vaos % 2 == 1 else 0
    while r > 0:
        a, b = meio - d - (0 if vaos % 2 == 1 else 1), meio + d
        if a < 0 or b >= vaos:
            break
        if a != b:
            cont[a] += 1
            cont[b] += 1
            r -= 2
        d += 1
    return cont


def _posicoes_no_corte(arr: dt.Arranjo, ramos: int = 2) -> list[tuple[float, float]]:
    """(x, profundidade) das barras na ordem de ocupação: os cantos da 1ª camada, depois o resto. Com estribo de 4 ou
    6 ramos e barras bastantes na 1ª camada (D-412), as barras da 1ª camada ficam nos ramos (ramos igualmente
    espaçados, como no desenho) e as que sobram nos vãos entre ramos, em arranjo simétrico sempre que possível
    (`_extras_simetricos`); os ramos vêm primeiro."""
    pos = [(b.x, b.prof) for b in arr.barras]
    ordem = _ordem_cantos(arr)
    k = arr.por_camada[0] if arr.por_camada else 0
    if ramos <= 2 or k < ramos:
        return [pos[i] for i in ordem]
    xs = sorted(pos[i][0] for i in range(k))
    prof = pos[0][1]
    x0, x1 = xs[0], xs[-1]
    ramos_x = [x0 + (x1 - x0) * i / (ramos - 1) for i in range(ramos)]
    cont = _extras_simetricos(k - ramos, ramos - 1)
    extras = [ramos_x[g] + (ramos_x[g + 1] - ramos_x[g]) * (i + 1) / (cont[g] + 1)
              for g in range(ramos - 1) for i in range(cont[g])]
    primeira = [ramos_x[0], ramos_x[-1]] + ramos_x[1:-1] + extras
    return [(xx, prof) for xx in primeira] + pos[k:]


def cortes(arm: ArmacaoViga, res: ResultadoViga, par: ParametrosArmacao = ParametrosArmacao()) -> list[CorteSecao]:
    """Um corte em cada seção de cálculo do V.5 (meio dos vãos e apoios), com as barras que passam ali nas posições do
    arranjo real (`detalhamento.arranjar`, o mesmo da cobertura). Em cada face, um só arranjo com todas as barras
    (V.6c3b): as principais primeiro (as mais longas nos cantos, que seguram o estribo), depois as dobradas de
    suspensão (V.6c3a), o As′ e os porta-estribos, com o maior φ no espaçamento. O que não forma arranjo vai para os
    avisos do corte. Coordenadas em cm a partir do canto inferior esquerdo da alma; y = profundidade na face inferior
    e h − profundidade na superior."""
    ent, pv = res.entrada, res.parametros
    bw, h, c = ent.b * CM, ent.h * CM, pv.cobrimento * CM
    saida = []
    # mudança de seção no meio do vão (exemplo V40 do escritório, 18/11/2026): um corte no meio de cada trecho do vão
    pontos = []
    # D-2707: um corte só por vão no negativo do meio, o do maior trecho (os outros levam barras iguais ou menores); a
    # menos de h de um apoio não sai corte (cairia sobre as barras dele)
    secoes_calculo = sorted((f for f in res.flexao if "(negativo" not in f.rotulo or (
        f.rotulo.endswith("(negativo)") and all(min(abs(f.s - a.s0), abs(f.s - a.s1)) >= ent.h for a in ent.apoios))),
        key=lambda f: f.s)
    if not secoes_calculo:
        # T.10b (Eng. Rodrigo, 05/12/2026: «por que as vigas ficaram sem os cortes?»): viga do TQS sem esforços (grelha
        # que não resolve) não tem seção de cálculo; o corte fica no meio de cada vão, como o do vão no V.5
        secoes_calculo = [SimpleNamespace(rotulo=f"Vão {v.indice}", s=0.5 * (v.s0 + v.s1)) for v in ent.vaos]
    for sf in secoes_calculo:
        v = None if sf.rotulo.startswith("Apoio") else next(
            (v for v in ent.vaos if v.s0 - 1e-6 <= sf.s <= v.s1 + 1e-6), None)
        subs = ent.subtrechos(v) if (v is not None and ent.secoes) else []
        if len(subs) > 1:
            pontos += [(sf.rotulo, 0.5 * (a + b)) for a, b, _b, _h in subs]
        else:
            pontos.append((sf.rotulo, sf.s))
    # «Adicionar corte» do editor (Eng. Rodrigo, 23/11/2026): os cortes pedidos, além dos das seções de cálculo
    nomes = {}
    for x, nome in sorted(getattr(ent, "cortes_extras", ()) or ()):
        if ent.s_inicio - 1e-6 <= x <= ent.s_fim + 1e-6:
            pontos.append((CORTE_PEDIDO, float(x)))
            nomes[len(pontos) - 1] = nome
    for k, (rotulo, x) in enumerate(pontos):
        if ent.secoes:                                                  # D-411: a seção de cálculo do corte
            bw, h = (v * CM for v in _secao_do_corte(ent, x, rotulo))
        pecas: list[BarraNoCorte] = []
        avisos: list[str] = []
        rebaixadas = []
        if getattr(ent, "degraus", None):
            # D-798: barra de cima que passa reta pelo degrau fica sob o topo mais baixo; no corte do trecho alto ela
            # sai Δ abaixo das outras, num arranjo próprio
            def _abaixo(b_) -> float:
                pts = [b_.s0 + 1e-4, b_.s1 - 1e-4] + [sd for sd, _a, _b in ent.degraus if b_.s0 < sd < b_.s1]
                return (max(ent.desnivel(p_) for p_ in pts) - ent.desnivel(x)) * CM
            rebaixadas = [(b, _abaixo(b)) for b in arm.barras if b.face == SUPERIOR
                          and b.s0 - 1e-6 <= x <= b.s1 + 1e-6 and _abaixo(b) > 0.5]
            for b, delta in rebaixadas:
                try:
                    arr_r = dt.arranjar(b.qtd, b.phi, bw, c, pv.phi_estribo, par.brita, par.vibrador_na(SUPERIOR))
                except dt.ErroDetalhamento:
                    continue
                for px, prof in _posicoes_no_corte(arr_r)[:b.qtd]:
                    pecas.append(BarraNoCorte(arm.marca(b), round(px, 3), round(h - prof - delta, 3), b.phi))
        levantadas = []
        if ent.secoes or ent.desniveis:
            # D-2705: a barra de baixo da viga mais rasa entra reta na mais funda, Δ acima do fundo dela; as do mesmo nível
            # formam um só arranjo. O fundo do corte é o do lado que tem a altura dele (na face, `desnivel` já é o do outro)
            faces = [s for a in ent.apoios if a.s0 - 1e-3 <= x <= a.s1 + 1e-3 for s in (a.s0 - 1e-3, a.s1 + 1e-3)]
            base = next((_fundo_da_viga(ent, s) for s in [x + 1e-4, x - 1e-4, *faces]
                         if abs(ent.secao(s)[1] * CM - h) < 0.5), None)
            niveis: dict[float, list] = {}
            for b in arm.barras:
                delta = _nivel_da_barra(b, ent) - base if base is not None else 0.0
                if b.face == INFERIOR and b.s0 - 1e-6 <= x <= b.s1 + 1e-6 and delta > 0.5:
                    niveis.setdefault(round(delta, 1), []).append(b)
                    levantadas.append(b)
            for delta, do_nivel in niveis.items():
                do_nivel.sort(key=lambda b: (b.papel != PRINCIPAL, -(b.s1 - b.s0)))
                donos = [b for b in do_nivel for _ in range(b.qtd)]
                maior = max(b.phi for b in do_nivel)
                try:
                    arr_l = dt.arranjar(max(2, len(donos)), maior, bw, c, pv.phi_estribo, par.brita, par.vibrador_na(INFERIOR))
                except dt.ErroDetalhamento:
                    avisos.append(f"Corte em s = {_n(x)} m: {len(donos)} barras {INFERIOR} (até Ø{_b(maior)}) não cabem na seção.")
                    continue
                for (px, prof), b in zip(_posicoes_no_corte(arr_l), donos):
                    pecas.append(BarraNoCorte(arm.marca(b), round(px, 3), round(prof + delta, 3), b.phi))
        for face in (INFERIOR, SUPERIOR):
            aqui = [b for b in arm.barras if b.face == face and b.s0 - 1e-6 <= x <= b.s1 + 1e-6
                    and not any(b is r for r in [q for q, _d in rebaixadas] + levantadas)]
            por_papel = {p: sorted((b for b in aqui if b.papel == p), key=lambda b: -(b.s1 - b.s0))
                         for p in (PRINCIPAL, COMPRIMIDA, PORTA, CANTO)}
            dob = [d for d in arm.dobradas if _dobrada_na_face(d, face, x)]
            # D-554 item 17 (Eng. Rodrigo, 24/11/2026): as dobradas da cortante têm lugar reservado na 1ª camada do
            # positivo, logo depois das barras de canto, em todos os cortes (as barras corridas não mudam de lugar
            # ao longo da viga), e a coluna acima da vaga fica livre (a parte inclinada sobe por ela); a vaga só
            # aparece com barra onde passa o trecho reto de baixo da dobrada
            vagas = _vagas_dobradas(arm) if face == INFERIOR else []
            grupo = por_papel[PRINCIPAL] + dob + por_papel[COMPRIMIDA] + por_papel[PORTA]
            grupo = grupo + por_papel[CANTO]
            n = sum(b.qtd for b in grupo)
            if not grupo:
                continue
            if n < 2:
                avisos.append(f"Corte em s = {_n(x)} m: {n} barra {face} não forma arranjo; fica fora do corte.")
                continue
            phi = max([b.phi for b in grupo] + [d.phi for v in vagas for d in v])
            est_x = next((e for e in arm.estribos if not e.suspensao and e.s0 - 1e-6 <= x <= e.s1 + 1e-6), None)
            n += len(vagas)
            bloq, extra, arr = set(), 0, None
            try:
                for _ in range(12):
                    arr = dt.arranjar(n + extra, phi, bw, c, pv.phi_estribo, par.brita, par.vibrador_na(face))
                    pos = _posicoes_no_corte(arr, est_x.ramos if est_x else 2)
                    xs_v = [pos[i][0] for i in range(2, min(2 + len(vagas), len(pos)))]
                    bloq = {i for i in range(2 + len(vagas), len(pos))
                            if any(abs(pos[i][0] - xv) < phi / 10.0 for xv in xs_v)}
                    if len(bloq) <= extra:
                        break
                    extra = len(bloq)
            except dt.ErroDetalhamento:
                avisos.append(f"Corte em s = {_n(x)} m: {n} barras {face} (até Ø{_b(phi)}) não cabem na seção.")
                continue
            if vagas and (arr.por_camada[0] if arr.por_camada else 0) < 2 + len(vagas):
                avisos.append(f"Corte em s = {_n(x)} m: as {len(vagas)} dobradas da cortante não cabem na 1ª camada "
                              f"com as barras de canto.")
            donos = [b for b in grupo if getattr(b, "papel", "") != CANTO for _ in range(b.qtd)]
            # a barra do canto sem continuidade ocupa o 2º canto da 1ª camada (V40 do escritório: N3)
            donos[1:1] = [b for b in por_papel[CANTO] for _ in range(b.qtd)]
            donos[2:2] = [next((d for d in v if _dobrada_cortante_embaixo(d, x)), None) for v in vagas]
            livres = [q for i, q in enumerate(_posicoes_no_corte(arr, est_x.ramos if est_x else 2)) if i not in bloq]
            for (px, prof), dono in zip(livres, donos):
                if dono is None:                                    # vaga de dobrada da cortante, vazia aqui
                    continue
                y = prof if face == INFERIOR else h - prof
                pecas.append(BarraNoCorte(arm.marca(dono), round(px, 3), round(y, 3), dono.phi))
        est = next((e for e in arm.estribos if not e.suspensao and e.s0 - 1e-6 <= x <= e.s1 + 1e-6), None)
        pele = next((b for b in arm.barras if b.face == PELE and b.s0 - 1e-6 <= x <= b.s1 + 1e-6), None)
        letra = nomes.get(k) or chr(ord("A") + k % 26) * (1 + k // 26)
        saida.append(CorteSecao(f"{letra}-{letra}", rotulo, x, bw, h,
                                tuple(sorted(pecas, key=lambda q: (q.y, q.x))),
                                arm.marca(est) if est else None, arm.marca(pele) if pele else None,
                                tuple(avisos),
                                tuple((lado, topo * CM, esp * CM) for lado, topo, esp in ent.lajes_em(x))))
    return saida


def _secao_do_corte(ent, x: float, rotulo: str) -> tuple[float, float]:
    """(b, h) em m do corte em x (D-411): no apoio, a menor dos dois lados; no vão, a do vão."""
    if rotulo.startswith("Apoio"):
        ap = next((a for a in ent.apoios if a.s0 - 1e-6 <= x <= a.s1 + 1e-6), None)
        if ap is not None:
            return ent.secao_apoio(ap)
    v = next((v for v in ent.vaos if v.s0 - 1e-6 <= x <= v.s1 + 1e-6), None)
    if v is not None and len(ent.subtrechos(v)) > 1:                   # o trecho do vão (exemplo V40)
        return ent.secao(x)
    return ent.secao_vao(v) if v is not None else ent.secao(x)


def _vagas_dobradas(arm) -> list[list]:
    """D-554 item 17: as vagas da 1ª camada do positivo para as dobradas da cortante. Uma vaga recebe dobradas que não
    se sobrepõem no comprimento (extensão inteira, das pontas de cima às de baixo); o número de vagas é o maior número de
    barras dobradas ao mesmo tempo. Devolve, por vaga, as dobradas que a usam (cada uma ocupa `qtd` vagas)."""
    vagas: list[list] = []
    for d in sorted(getattr(arm, "dobradas_cortante", ()), key=lambda d: d.s0):
        livres = [v for v in vagas if all(d.s0 >= b - 1e-9 or d.s1 <= a + 1e-9 for a, b, _d in v)]
        for k in range(d.qtd):
            if k < len(livres):
                livres[k].append((d.s0, d.s1, d))
            else:
                vagas.append([(d.s0, d.s1, d)])
    return [[d for _a, _b, d in v] for v in vagas]


def _dobrada_cortante_embaixo(d: DobradaCortante, x: float) -> bool:
    """x no trecho reto de baixo da dobrada da cortante (da dobra até a ponta, para o lado do vão)."""
    a, b = sorted((d.s_inf, d.s_inf + d.sentido * d.reto_inf / CM))
    return a - 1e-6 <= x <= b + 1e-6


def _dobrada_na_face(d: DobradaViga, face: str, x: float) -> bool:
    """A dobrada passa em x pelo trecho reto de baixo (face inferior) ou por um dos de cima (superior)."""
    a, b = d.reto_inf / 2.0 / CM, (d.reto_inf / 2.0 + d.projecao) / CM
    if face == INFERIOR:
        return d.s - a - 1e-6 <= x <= d.s + a + 1e-6
    return d.s0 - 1e-6 <= x <= d.s - b + 1e-6 or d.s + b - 1e-6 <= x <= d.s1 + 1e-6


def _b(phi: float) -> str:
    return f"{phi:g}".replace(".", ",")


def _n(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


__all__ = ["Ancoragem", "ArmacaoViga", "BarraViga", "CargaIndireta", "CorteSecao", "DobradaCortante", "DobradaViga", "EstriboViga",
           "ParametrosArmacao", "ancoragem", "armar_viga", "boa_aderencia", "capacidade", "cobertura", "cortes",
           "descobertos", "gancho_estribo", "perna_minima", "suspender", "tabela"]
