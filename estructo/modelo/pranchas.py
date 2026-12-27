"""Critérios da distribuição automática de pranchas (D.2O.3, pedido DOC-05 de 07/11/2026). Sem Qt.

Só os dados e a validação: o algoritmo que distribui os detalhes nas folhas vem no G11A (G.6). Os valores
do selo são o padrão provisório do escritório (08/11/2026); margens e espaçamentos ainda são hipótese (DUVIDAS D-14). Dimensões em mm de papel,
a única grandeza do Estructo que não segue o ADR-0001, porque é medida da folha e não da estrutura.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field, fields

from estructo.modelo.emissao import CONTEUDOS_FOLHA, FORMATOS_FOLHA, formatos_do_conteudo

ORDENACOES = ("Manter a sequência numérica", "Otimizar a área útil")
# P.7m5: o carimbo do escritório (referências 004/006, pedido de 15/11/2026) ou o provisório da P.7b (D-263)
MODELOS_CARIMBO = ("Escritório", "Provisório")
# observações da prancha de armação, como na referência 006 (texto do escritório, não de norma)
OBSERVACOES_ARMACAO = (
    "1. AS ARMADURAS DEVEM ESTAR LIMPAS, DE ACORDO COM O QUE SE ESTABELECE NAS NORMAS DE EXECUÇÃO, COM AS FERRAGENS "
    "DEVIDAMENTE POSICIONADAS CONFORME INDICA O PROJETO, UTILIZANDO-SE DE POSICIONADORES E ESPAÇADORES ADEQUADOS, "
    "GARANTINDO OS COBRIMENTOS;\n"
    "2. FATOR ÁGUA/CIMENTO A/C < 0.55;\n"
    "3. AÇOS\n"
    "   - CA50 = 500MPa;\n"
    "   - CA60 = 600MPa;\n"
    "4. DEMAIS CONSIDERAÇÕES VIDE PRANCHA DE FÔRMAS.")
TIPOS_RELACAO = ("Completa (posição, bitola, quantidade, comprimentos)", "Resumida (posição, bitola, quantidade)")
APRESENTACOES_RESUMO = ("Por bitola", "Por bitola e tipo de aço")
LINHAS_ESTRIBOS_GABARITO = ("Contínua", "Tracejada", "Traço-ponto")
# EO.5 (07/12/2026, D-1350): a data no carimbo; a emissão real da OBRA-3 escreve «02/12/2026» (o template, «dezembro/2025»)
FORMATOS_DATA = ("dd/mm/aaaa", "mês/aaaa")

# campo: (mínimo, máximo) dos valores numéricos, em mm ou %
FAIXAS = {
    "largura_selo": (50.0, 300.0), "altura_selo": (20.0, 300.0), "largura_campo_pecas": (0.0, 300.0),
    "margem_esquerda": (0.0, 50.0), "margem_demais": (0.0, 50.0),
    "espacamento_horizontal": (0.0, 200.0), "afastamento_moldura": (0.0, 100.0), "espacamento_vertical": (0.0, 200.0),
    "acrescimo_peso": (0.0, 50.0), "acrescimo_peso_protensao": (0.0, 50.0),
    "altura_texto_carimbo": (1.0, 10.0), "altura_titulo_carimbo": (1.0, 15.0),
    "largura_notas": (0.0, 400.0), "largura_corte": (0.0, 400.0), "altura_corte": (0.0, 400.0),
    "texto_minimo_corte": (0.5, 10.0), "escala_corte": (10, 5000),
    "regularizacao_contrapiso": (0.0, 50.0), "regularizacao_lajes": (0.0, 50.0),
    "ampliacao_chamada": (1.0, 20.0),
    "altura_detalhes_tipicos": (0.0, 300.0), "altura_pe_vigas_protendidas": (0.0, 300.0), "altura_detalhes_tipicos_armaduras": (0.0, 300.0),
    "altura_notas_armaduras": (0.0, 600.0),
    "cor_ferro": (1, 255), "cor_hachura_pilar": (1, 255),
    "cor_textos": (1, 255), "cor_arranques": (1, 255), "cor_barras_cortadas": (1, 255), "cor_indicacao": (1, 255),
    "cor_titulos": (1, 255), "cor_faixa": (1, 255), "cor_nuvem": (1, 255), "cor_estribos_gabarito": (1, 255),
    "cor_enchimentos": (1, 255), "cor_corte_secao": (1, 255), "cor_corte_vista": (1, 255),
    "espessura_corte_secao": (0.05, 2.0), "espessura_corte_vista": (0.05, 2.0),
}
# P.7b: campos que o modelo do código da folha pode usar (`modelo_codigo`, formatação do Python)
CAMPOS_CODIGO = {"disciplina": "EST", "pavimento": "TER", "numero": 1, "total": 1, "formato": "A1", "fase": "PE",
                 # 07/12/2026: os campos da nomenclatura do escritório (NUMPLA-AGE-FASE-OBRA-PLANOS-CODELEM-LOCAL-RXX)
                 "agente": "SCO", "obra": "OBR", "planos": "FOR", "elemento": "FOR", "revisao": 0}
# os modelos padrão antigos: os arquivos que ainda os usam passam ao padrão do escritório (07/12/2026)
MODELOS_CODIGO_ANTIGOS = ("{disciplina}-{pavimento}-{numero:02d}", "{disciplina}-{fase}-{pavimento}-{numero:02d}")


INDIVIDUAL, VARIAS = "individual", "varias"                  # MET.22e: folhas da fabricação metálica
FORMATOS_METALICAS = {INDIVIDUAL: ("A4", "A3", "A2"), VARIAS: ("A2", "A1")}
GRUPOS_METALICAS = ("met_ligacoes", "met_conjuntos", "met_chapas")


@dataclass
class CriteriosPranchas:
    # folha e selo
    formato: str = "A1"
    # selo (carimbo): 180 × 120 mm e campo "Peças detalhadas" de 160 mm, padrão provisório do Eng. Rodrigo em
    # 08/11/2026 (DUVIDAS D-14), tirado dos critérios de plotagem do TQS do escritório; o modelo de folha e
    # carimbo do escritório substitui estes valores quando chegar
    # P.7m5 (pedido de 15/11/2026 01h38–01h40 Cuiabá: «inclusive a folha e o carimbo», «deixe exatamente idêntico»):
    # o carimbo do escritório tem medidas fixas, 175 × 196,4 mm com a tabela de revisões (referência 004), e as
    # observações da armação logo acima dele. O tamanho abaixo vale para o carimbo provisório.
    modelo_carimbo: str = MODELOS_CARIMBO[0]
    largura_selo: float = 180.0           # mm
    altura_selo: float = 120.0            # mm
    escritorio_nome: str = ""             # o quadro do logotipo: nome, endereço e contato do escritório
    escritorio_endereco: str = ""
    escritorio_contato: str = ""
    desenhista: str = ""                  # sigla da coluna «DES.» das revisões
    observacoes_armacao: str = OBSERVACOES_ARMACAO   # linhas separadas por \n
    # EO.5b (08/12/2026, entrega real da OBRA-3): as observações só saem nas pranchas de armação que as levam na entrega
    # (fundações 003, lajes 027); as de pilares (006–008) e de vigas (010–030) não têm o quadro, e a relação do aço
    # desce até as revisões (sem ele, a OBRA-3 pedia uma 4ª folha de pilares)
    observacoes_pilares: bool = False
    observacoes_vigas: bool = False
    camada_faixa: str = "22"              # faixa «PROJETO ESTRUTURAL» (SOLID na camada 22, cor 1, na referência)
    cor_faixa: int = 1
    cor_faixa_pdf: str = "#A9A9A9"        # cinza da faixa no PDF 006
    # P.7p: emissão. Nuvem de revisão em volta dos detalhes alterados, com o triângulo do número da revisão (só a da
    # revisão atual; hipótese D-351), e cada emissão numa pasta própria «Emissão aaaa-mm-dd»
    nuvem_revisao: bool = True
    camada_nuvem: str = "NUVEM"
    cor_nuvem: int = 1
    pasta_por_emissao: bool = True
    largura_campo_pecas: float = 160.0    # mm, campo "Peças detalhadas" do carimbo
    margem_esquerda: float = 25.0         # mm, lado da encadernação
    margem_demais: float = 10.0           # mm, direita, superior e inferior
    espacamento_horizontal: float = 20.0  # mm entre detalhes
    espacamento_vertical: float = 20.0    # mm entre detalhes
    # afastamento mínimo dos detalhes até a moldura (pedido do Eng. Rodrigo de 14/11/2026 04h27 UTC: o título do
    # primeiro detalhe encostava na margem); a caixa do documento não conta a altura dos textos do título, por isso
    # o valor inicial cobre o nome (4,8 mm) com folga (hipótese)
    afastamento_moldura: float = 10.0     # mm
    # caderno: folha menor, com redução de escala opcional
    caderno: bool = False
    formato_caderno: str = "A3"
    permitir_reducao_escala: bool = False
    ordenacao: str = ORDENACOES[0]
    # relação do aço
    tipo_relacao: str = TIPOS_RELACAO[0]
    numero_inicial: int = 1               # primeira posição (N1)
    indicar_comprimento_total: bool = True
    relacao_por_elemento: bool = False
    relacao_por_prancha: bool = True
    # resumo do aço
    apresentacao_resumo: str = APRESENTACOES_RESUMO[0]
    acrescimo_peso: float = 7.5           # % sobre o peso do aço passivo (perdas), DUVIDAS D-06 (08/11/2026)
    so_resumo: bool = False
    comprimento_unitario: bool = False
    representar_curvatura: bool = True
    acrescimo_peso_protensao: float = 0.0  # % sobre o peso do aço de protensão
    # carimbo provisório por campos (P.7b, D-263): alturas de texto em mm de papel e o código da folha. O código segue
    # a nomenclatura do escritório nas siglas dos pavimentos (D-23); modelo EST-<sigla>-<nº> confirmado (D-342, 14/11/2026)
    altura_texto_carimbo: float = 2.5     # mm, valores das células
    altura_titulo_carimbo: float = 3.5    # mm, título da folha
    disciplina_codigo: str = "EST"
    # 25/11/2026 (decisão do Eng. Rodrigo no cartão: a fase vai no código da folha): EST-PE-TER-09; siglas da fase em
    # `emissao.SIGLAS_FASE` (EP, PB, PE, LO)
    # 07/12/2026 (Eng. Rodrigo: «a numeração da folha sempre é no início», com o PDF 000-MODELO-NOMENCLATURA DE
    # ARQUIVOS_R00): a nomenclatura do escritório NUMPLA-AGE-FASE-OBRA-PLANOS-CODELEM-LOCALIZAÇÃO-RREVISÃO, por
    # exemplo 002-SCO-PE-EE3-PLA-FUN-LOC-R00; PLANOS, CODELEM e LOCALIZAÇÃO saem do conteúdo e do pavimento da folha
    # (`carimbo.partes_do_codigo`, hipóteses na D-1300)
    modelo_codigo: str = "{numero:03d}-{agente}-{fase}-{obra}-{planos}-{elemento}-{pavimento}-R{revisao:02d}"
    agente_codigo: str = "SCO"            # AGE: estrutura de concreto (SCO, STR, SFN, SMT, SMD, PRE, SAE, CON, SPC)
    obra_codigo: str = ""                 # OBRA, 3 a 10 caracteres; vazio = sem sigla de obra no código (EO.5, D-1350)
    formato_data: str = FORMATOS_DATA[0]  # data no carimbo (EO.5, D-1350)
    # áreas reservadas da folha (pedido do Eng. Rodrigo, 14/11/2026 02h07 UTC, croqui sobre a folha A1): notas na
    # coluna acima do carimbo, até o topo da moldura; corte esquemático à esquerda do carimbo, no pé da folha;
    # detalhes típicos na faixa do pé, da margem esquerda até o corte. Medidas iniciais tiradas do croqui (hipótese)
    reservar_notas: bool = True
    largura_notas: float = 180.0          # mm (a largura do carimbo)
    reservar_corte: bool = True
    largura_corte: float = 90.0           # mm
    altura_corte: float = 150.0           # mm
    # menor texto impresso do corte esquemático na folha de fôrmas: a escala do corte é escolhida por ele (pedido do
    # Eng. Rodrigo, 27/11/2026 12h50 Cuiabá: «pelo menos 2 mm impresso»)
    texto_minimo_corte: float = 2.0       # mm
    # EO.1/OBRA-3 R02 (08/12/2026, entrega 002/009/012/021/029): o quadro «NOTA: OS NÍVEIS APRESENTADOS NESTE ESQUEMA SE
    # REFEREM AO NÍVEL OSSO (N.O) DA ESTRUTURA» à esquerda do corte esquemático, com as espessuras de regularização
    nota_corte: bool = True
    regularizacao_contrapiso: float = 10.0  # cm
    regularizacao_lajes: float = 5.0        # cm
    # chamada de detalhe ampliado (pedido do Eng. Rodrigo, 04/12/2026 18h58 Cuiabá): o ampliado sai na escala do desenho
    # dividida por isto, «o dobro do tamanho da escala definida no desenho» (1:50 → 1:25), configurável
    ampliacao_chamada: float = 2.0
    # o retângulo da região no desenho de origem (pedido de 04/12/2026 19h38 Cuiabá: «tracejadas, configurável»)
    linha_regiao_chamada: str = "Tracejada"
    # 04/12/2026 18h22 Cuiabá: o corte na folha a ~60 % do que saía (1:150 → 1:250); os textos ficam com
    # `texto_minimo_corte` impressos em qualquer escala (18h56: escala livre pelo botão direito, texto fixo)
    # 08/12/2026 (cartão, Eng. Rodrigo): 1:200, do tamanho do corte da entrega da OBRA-3 (EO.1 folha 002)
    escala_corte: int = 200               # 1:N inicial; não cabendo, a seguinte da lista que couber
    # EO.1 folha 002 (08/12/2026, revisão contra a entrega): no corte da folha, o nome do pavimento dentro do andar e
    # sem a coluna de nomes da esquerda, como o corte esquemático das pranchas do escritório
    nomes_no_andar_corte: bool = True
    reservar_detalhes_tipicos: bool = True
    altura_detalhes_tipicos: float = 100.0  # mm
    # pranchas de armadura (conteúdo «Armação de …», pedido do Eng. Rodrigo de 14/11/2026 04h13–04h15 UTC): a tabela
    # geral do aço no canto de cima à direita (no alto da coluna de notas), sem o corte esquemático e com a faixa de
    # detalhes típicos mais baixa (65 mm tirados do croqui, hipótese), da margem esquerda até o carimbo
    tabela_aco_no_canto_armaduras: bool = True
    # EO.1 folha 003 da OBRA-3 (Eng. Rodrigo, 08/12/2026 23h57 UTC): as sapatas sem os títulos «CORTE A-A/B-B», como a
    # entrega do escritório; as marcas A e B na planta ficam (cartão: «Manter como está» para as marcas)
    titulos_corte_sapatas: bool = False
    reservar_corte_armaduras: bool = False
    # pedido de 15/11/2026 01h34 Cuiabá: na prancha de armadura há poucas notas e poucos detalhes típicos, e a folha
    # deve levar mais detalhamentos: a faixa do pé fica livre (0) e as notas ocupam só um trecho acima do carimbo,
    # como na prancha de sapatas do escritório (privado/REF-PRANCHAS, ~60 mm de observações; hipótese, D-346)
    altura_detalhes_tipicos_armaduras: float = 0.0  # mm
    altura_notas_armaduras: float = 60.0            # mm acima do carimbo; 0 = até o topo da moldura
    # pedido de 15/11/2026 01h34 Cuiabá: detalhes em linhas alinhadas pelo topo, em ordem crescente da esquerda para
    # a direita e de cima para baixo, com o espaçamento mínimo (na «sequência numérica»)
    distribuir_em_linhas: bool = True
    # saída da folha (pedidos do Eng. Rodrigo de 14/11/2026 04h27 UTC): as notas de cada detalhe não saem na folha;
    # as barras vão para a camada FERRO, cor 160 (azul); a hachura do pilar com a cor 253 e o contorno preto
    notas_dos_detalhes: bool = False
    camada_ferro: str = "FERRO"
    cor_ferro: int = 160                  # ACI
    # pedido de 15/11/2026 01h36 Cuiabá: «a hachura do pilar deve ser um pouco mais clara e não deve sobrepor à linha
    # de borda do contorno do pilar»; 02h15: não é recuo, a hachura fica por baixo da linha do contorno (ordem de
    # desenho). Referências do escritório (privado/REF-PRANCHAS): no DXF 004 o pilar é SOLID na camada HACHURA, cor 9
    # (era 253, mais escura); no PDF 006 o cinza é RGB (235, 242, 242).
    cor_hachura_pilar: int = 9            # ACI, no DXF
    cor_hachura_pilar_pdf: str = "#EBF2F2"  # no PDF e na tela
    # pedido de 15/11/2026 01h38 Cuiabá: «gostaria que as cores no DXF obedecessem exatamente essas cores (pode alterar
    # no padrão para que saia nesse exato formato (cor e layer); inclusive a folha e o carimbo)». Camadas e cores da
    # referência 004 (privado/REF-PRANCHAS), todas as entidades com a cor da camada (BYLAYER). Desligado, cada nível
    # sai na camada dele (N2xx) como antes. D-348.
    camadas_do_escritorio: bool = True
    camada_textos: str = "TEXTARM"        # contornos, cotas, textos, folha, carimbo e tabela de aço
    cor_textos: int = 50
    camada_arranques: str = "FERROLONG"   # arranques e barras ocultas
    cor_arranques: int = 4
    camada_barras_cortadas: str = "LINHACOTA"   # círculos das barras cortadas
    cor_barras_cortadas: int = 3
    camada_indicacao: str = "INDICACAO"   # hachura do lastro, terreno e aterro
    cor_indicacao: int = 1
    camada_hachura_pilar: str = "HACHURA"
    camada_titulos: str = "TITULOS"       # título de cada detalhe
    cor_titulos: int = 124
    # pedido do Eng. Rodrigo (18/11/2026): as linhas dos estribos dentro da viga (opção «Vigas: estribos no gabarito»
    # dos critérios de detalhamento) em cinza claro, com a cor e o estilo de linha configuráveis
    camada_estribos_gabarito: str = "ESTRIBOGAB"
    cor_estribos_gabarito: int = 9        # ACI, cinza claro
    cor_estribos_gabarito_pdf: str = "#C0C0C0"
    linha_estribos_gabarito: str = "Contínua"
    # pedido do Eng. Rodrigo (22/11/2026 10h44 Cuiabá): os blocos de EPS da armadura positiva da treliçada em cinza
    # claro, na camada BLOCOEPS cor 9 como a prancha 015 do escritório
    camada_enchimentos: str = "BLOCOEPS"
    cor_enchimentos: int = 9              # ACI, cinza claro
    cor_enchimentos_pdf: str = "#C0C0C0"
    # (Eng. Rodrigo, 09/12/2026, folha 012 da OBRA-3 R02: «diferencie as cores da arquitetura e das linhas do EPS»,
    # «deixe a arquitetura em uma cor de areia ou marrom bem claro»): na planta de fôrmas o EPS em cinza claro, como a
    # entrega, e a arquitetura ao fundo (e o pavimento vizinho) em areia
    cor_enchimentos_planta_pdf: str = "#C0C0C0"
    cor_arquitetura_planta_pdf: str = "#DCC9A6"
    # (Eng. Rodrigo, 09/12/2026, folha 012 da OBRA-3 R02: «hachura amarela com listras laranjas com transparência de
    # uns 60%» nas vigas protendidas, D-1337): o fundo e as listras na planta de fôrmas, clareados pela transparência
    cor_protendida_planta_pdf: str = "#FFF6CC"      # D-1742b: o amarelo claro com 20 %
    cor_listras_protendida_planta_pdf: str = "#FFA040"      # D-1800: listras mais evidentes
    # D-1742 (Eng. Rodrigo, 10/12/2026 23h22 UTC, VPROT102 da OBRA-2: «adicione 60% de transparência na hachura de vigas
    # protendidas»): mais 60 % sobre os 60 % de antes, 1 − 0,4 × 0,4 = 84 %. D-1742b (11/12/2026 01h16 UTC: «diminua a
    # transparência e troque o amarelo para ficar equivalente»): 20 % com as cores que, a 20 %, dão o mesmo tom dos 84 %
    transparencia_protendida_planta_pdf: int = 20       # %: 0 = cor cheia, 100 = some
    # (Eng. Rodrigo, 10/12/2026, folha 023 da OBRA-3 R02: «os pilares que morrem devem receber uma hachura sólida cinza
    # escura; no estructo está sólida completamente preto»): o preenchimento do pilar que morre na planta de fôrmas,
    # medido na entrega 021 (#727272)
    cor_pilar_morre_planta_pdf: str = "#727272"
    # (Eng. Rodrigo, 10/12/2026, folha 023: «faltou os cortes rebatidos»): o preenchimento da seção rebatida na planta
    # de fôrmas, medido na entrega 021 (#CCCCCC)
    cor_corte_rebatido_planta_pdf: str = "#CCCCCC"
    # D-1744 (Eng. Rodrigo, 10/12/2026 00h42 UTC de 11/12, Cobertura da OBRA-2: «adicione transparência na hachura de
    # desnível (50%) cor 9 do autocad»): a hachura de desnível (laje e viga) na planta de fôrmas, clareada como a da
    # viga protendida (ACI 9 = #C0C0C0)
    cor_desnivel_planta_pdf: str = "#C0C0C0"
    transparencia_desnivel_planta_pdf: int = 50         # %: 0 = cor cheia, 100 = some
    # pedido do Eng. Rodrigo (25/11/2026, Documentação › Folhas › «Nomenclatura das folhas»): por conteúdo da folha
    # («Armação de vigas»...), o nome padrão das folhas novas (modelo com {planta}; vazio = o nome de sempre) e os
    # formatos em ordem de preferência («A1», ou «A0, A1»: o primeiro em que o desenho cabe; vazio = `formato`)
    # pedido de 25/11/2026: a tarja «PROJETO NÃO LIBERADO PARA EXECUÇÃO!» (desenho do escritório, TARJA.dxf) sobre o
    # carimbo das folhas que não estão «Liberado para obra», na tela, no DXF (camada própria) e no PDF (na cor dela)
    tarja_nao_liberado: bool = True
    camada_nao_liberado: str = "NAOLIBERADO"
    # EO.2 (revisão de 07/12/2026 22h54 UTC: «não escolha as penas por conta própria»): camada, cor e espessura das
    # linhas do corte do edifício. Nomes das camadas da LAYERST de fôrmas do escritório (nível 30 SECVIGA = seção
    # cortada, nível 18 SECVIGA2 = vista); cores ACI das camadas 30 e 18 no DXF do corte da entrega real
    # (029-SCO-PE-CORTES-A-B da OBRA-3); espessura impressa medida no PDF da entrega (031/032): 0,381 mm em preto
    # nas duas. A vista mais fina que o corte foi pedida pelo Eng. Rodrigo (07/12/2026 18h53 Cuiabá), com a pena de
    # 0,212 mm da mesma entrega (D-1332). O DXF arredonda para o lineweight padrão mais próximo (0,40 e 0,20)
    camada_corte_secao: str = "SECVIGA"
    cor_corte_secao: int = 15
    espessura_corte_secao: float = 0.381  # mm impressos
    camada_corte_vista: str = "SECVIGA2"
    cor_corte_vista: int = 4
    espessura_corte_vista: float = 0.212  # mm impressos
    nomes_folhas: dict = field(default_factory=dict)
    formatos_folhas: dict = field(default_factory=dict)
    # MET.22e (25/12/2026): {conjunto de peças da fabricação metálica: [individual ou varias, formato]}; sem a chave, o de sempre
    arranjo_metalicas: dict = field(default_factory=dict)
    # OBRA-3 R02 (10/12/2026): a folha nova de vigas cujos detalhes cabem num formato menor sai nele (entrega 030 e 019
    # do Ático e do Hall em A2), até o mínimo; desligado, fica o primeiro dos formatos preferidos
    menor_formato_vigas: bool = True
    formato_minimo_vigas: str = "A2"
    menor_formato_lajes: bool = True        # o mesmo nas folhas de lajes (032 do Ático, cartão de 10/12/2026)
    formato_minimo_lajes: str = "A2"
    # G.10 (26/11/2026 23h22 Cuiabá): o estilo das perspectivas da folha «Perspectivas» (`estructo.perspectiva.
    # EstiloPerspectiva` em dicionário: Esquemático ou Realista, cores por grupo, sol, sombras, oclusão, textura,
    # resolução); vazio = o Esquemático da prancha 001 do escritório
    estilo_perspectiva: dict = field(default_factory=dict)
    # EO.3 (Eng. Rodrigo, 07/12/2026, «pacote completo» da planta de fôrmas, padrão de toda obra): o título de três
    # linhas no canto superior esquerdo da planta, as cotas internas automáticas (G.17) também na planta importada e os
    # detalhes típicos da biblioteca padrão na folha de fôrmas; a escolha dos típicos fica lembrada por pavimento
    # (id do pavimento → nomes dos detalhes; sem entrada, os sugeridos pelo que o pavimento tem)
    titulo_planta_formas: bool = True
    cotas_internas_formas: bool = True
    tipicos_formas: bool = True
    ambientes_formas: bool = True           # EO.3 (D-1322): nome e área dos ambientes da arquitetura ao fundo
    # GD.1 (Eng. Rodrigo, 11/12/2026): a arquitetura inserida como referência externa visível sai ao fundo da planta
    # de fôrmas da folha (D-1322); desligado, a folha sai só com a estrutura
    arquitetura_formas: bool = True
    # 10/12/2026 (OBRA-7, D-1493): a planta que não cabe na escala da vista sobe de formato (até o A0 estendido)
    # antes de cair de escala
    formato_cresce_planta: bool = True
    tipicos_por_pavimento: dict = field(default_factory=dict)
    # OBRA-3 R02, folha 016 (09/12/2026): o pé da folha das vigas protendidas (atenções, convenção dos cabos, notas de
    # protensão, DET.01/DET.02 e detalhes das ancoragens) vem destes detalhes típicos da biblioteca, nesta ordem
    tipicos_vigas_protendidas: list = field(default_factory=lambda: ["VIG-PROT-PE-DA-FOLHA"])
    # 13/12/2026 (planta de cargas, Eng. Rodrigo: «isso entra como detalhe típico»): as observações da tabela geral de
    # cargas com a figura dos eixos vêm destes detalhes típicos da biblioteca, logo abaixo da tabela, nesta ordem
    tipicos_tabela_cargas: list = field(default_factory=lambda: ["FUN-OBS-TABELA-CARGAS"])
    # OBRA-3 R02, folha 016 (09/12/2026): a coluna de notas da folha das vigas protendidas (memorial dos escoramentos,
    # concreto, carregamentos, cobrimentos, protensão, normas), detalhes típicos da biblioteca postos no alto da coluna
    # do carimbo; com ela, a relação do aço fica à esquerda da coluna, como a entrega. Lista vazia = sem a coluna.
    notas_vigas_protendidas: list = field(default_factory=lambda: ["VIG-PROT-NOTAS"])
    # com a coluna de notas, o pé da folha (os típicos acima) fica reservado nesta altura (mm), à esquerda do carimbo:
    # os detalhes e a relação do aço não descem nele (o pé da 016 tem 101 mm, a 10 mm da moldura)
    altura_pe_vigas_protendidas: float = 120.0


def _numero(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def validar_criterios_pranchas(c: CriteriosPranchas) -> list[tuple[str, str]]:
    """Lista de (campo, mensagem)."""
    erros = []
    for campo, (minimo, maximo) in FAIXAS.items():
        v = getattr(c, campo)
        if not _numero(v) or not minimo <= v <= maximo:
            erros.append((campo, f"{campo.replace('_', ' ')} deve estar entre {minimo:g} e {maximo:g}."))
    for campo, lista in (("formato", FORMATOS_FOLHA), ("formato_caderno", FORMATOS_FOLHA),
                         ("modelo_carimbo", MODELOS_CARIMBO),
                         ("ordenacao", ORDENACOES), ("tipo_relacao", TIPOS_RELACAO),
                         ("apresentacao_resumo", APRESENTACOES_RESUMO),
                         ("linha_estribos_gabarito", LINHAS_ESTRIBOS_GABARITO),
                         ("linha_regiao_chamada", LINHAS_ESTRIBOS_GABARITO), ("formato_data", FORMATOS_DATA)):
        if getattr(c, campo) not in lista:
            erros.append((campo, f"{campo.replace('_', ' ')} desconhecido ({getattr(c, campo)})."))
    if not isinstance(c.numero_inicial, int) or isinstance(c.numero_inicial, bool) or c.numero_inicial < 1:
        erros.append(("numero_inicial", "número inicial da relação deve ser inteiro ≥ 1."))
    for f in fields(c):
        if f.type in ("bool", bool) and not isinstance(getattr(c, f.name), bool):
            erros.append((f.name, f"{f.name.replace('_', ' ')} deve ser sim ou não."))
    for campo in ("cor_hachura_pilar_pdf", "cor_faixa_pdf", "cor_estribos_gabarito_pdf", "cor_enchimentos_pdf",
                  "cor_enchimentos_planta_pdf", "cor_arquitetura_planta_pdf", "cor_protendida_planta_pdf",
                  "cor_listras_protendida_planta_pdf", "cor_pilar_morre_planta_pdf",
                  "cor_corte_rebatido_planta_pdf", "cor_desnivel_planta_pdf"):
        if not (isinstance(getattr(c, campo), str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", getattr(c, campo))):
            erros.append((campo, f"{campo.replace('_', ' ')} deve ser #RRGGBB."))
    for campo, nome in (("transparencia_protendida_planta_pdf", "da viga protendida"),
                        ("transparencia_desnivel_planta_pdf", "do desnível")):
        t = getattr(c, campo)
        if not isinstance(t, int) or isinstance(t, bool) or not 0 <= t <= 100:
            erros.append((campo, f"transparência {nome} deve ser de 0 a 100 %."))
    for campo in ("camada_ferro", "camada_textos", "camada_arranques", "camada_barras_cortadas", "camada_indicacao",
                  "camada_hachura_pilar", "camada_titulos", "camada_faixa", "camada_nuvem",
                  "camada_estribos_gabarito", "camada_enchimentos", "camada_nao_liberado",
                  "camada_corte_secao", "camada_corte_vista"):
        if not (isinstance(getattr(c, campo), str) and re.fullmatch(r"[A-Za-z0-9_$\-]{1,255}", getattr(c, campo))):
            erros.append((campo, f"{campo.replace('_', ' ')}: nome de camada inválido."))
    if not (isinstance(c.agente_codigo, str) and re.fullmatch(r"[A-Z0-9]{3}", c.agente_codigo)):
        erros.append(("agente_codigo", "agente no código: 3 letras (SCO, STR, SFN, SMT, SMD, PRE, SAE, CON, SPC)."))
    if not (isinstance(c.obra_codigo, str) and re.fullmatch(r"(|[A-Z0-9]{3,10})", c.obra_codigo)):
        erros.append(("obra_codigo", "obra no código: de 3 a 10 letras ou algarismos, ou vazio (sem sigla de obra no código)."))
    for campo in ("disciplina_codigo", "modelo_codigo"):
        if not isinstance(getattr(c, campo), str) or not getattr(c, campo).strip():
            erros.append((campo, f"{campo.replace('_', ' ')} não pode ficar vazio."))
    if isinstance(c.modelo_codigo, str) and c.modelo_codigo.strip():
        try:
            c.modelo_codigo.format(**CAMPOS_CODIGO)
        except (KeyError, IndexError, ValueError, AttributeError):
            erros.append(("modelo_codigo", "modelo do código usa campo desconhecido (use {numero}, {agente}, {fase}, {obra}, "
                                           "{planos}, {elemento}, {pavimento}, {revisao}, {disciplina}, {total} e "
                                           "{formato})."))
    erros += _erros_nomenclatura(c)
    if not (isinstance(c.tipicos_por_pavimento, dict) and all(
            isinstance(k, str) and isinstance(v, list) and all(isinstance(n, str) for n in v)
            for k, v in c.tipicos_por_pavimento.items())):
        erros.append(("tipicos_por_pavimento", "os detalhes típicos por pavimento são listas de nomes."))
    if not (isinstance(c.tipicos_tabela_cargas, list) and all(isinstance(n, str) for n in c.tipicos_tabela_cargas)):
        erros.append(("tipicos_tabela_cargas", "os detalhes típicos da tabela de cargas são uma lista de nomes."))
    if not (isinstance(c.tipicos_vigas_protendidas, list)
            and all(isinstance(n, str) for n in c.tipicos_vigas_protendidas)):
        erros.append(("tipicos_vigas_protendidas", "os detalhes típicos das vigas protendidas são uma lista de nomes."))
    if not (isinstance(c.notas_vigas_protendidas, list)
            and all(isinstance(n, str) for n in c.notas_vigas_protendidas)):
        erros.append(("notas_vigas_protendidas", "as notas das vigas protendidas são uma lista de nomes."))
    if not isinstance(c.estilo_perspectiva, dict):
        erros.append(("estilo_perspectiva", "o estilo das perspectivas é uma tabela."))
    elif c.estilo_perspectiva:
        from estructo.perspectiva import EstiloPerspectiva
        try:
            erros += [("estilo_perspectiva", m) for m in EstiloPerspectiva.de_dict(c.estilo_perspectiva).validar()]
        except (TypeError, ValueError) as erro:
            erros.append(("estilo_perspectiva", f"estilo das perspectivas inválido ({erro})."))
    if not erros and c.largura_campo_pecas > c.largura_selo:
        erros.append(("largura_campo_pecas", "o campo \"Peças detalhadas\" não cabe na largura do selo."))
    if not erros and c.caderno and FORMATOS_FOLHA.index(c.formato_caderno) <= FORMATOS_FOLHA.index(c.formato):
        erros.append(("formato_caderno", "o caderno usa uma folha menor que a da prancha."))
    return erros


def _erros_nomenclatura(c: CriteriosPranchas) -> list[tuple[str, str]]:
    """Nomes e formatos por conteúdo da folha (pedido de 25/11/2026)."""
    erros = []
    if not isinstance(c.nomes_folhas, dict) or not isinstance(c.formatos_folhas, dict):
        return [("nomes_folhas", "nomes e formatos das folhas são tabelas por conteúdo.")]
    for conteudo, nome in c.nomes_folhas.items():
        if conteudo not in CONTEUDOS_FOLHA:
            erros.append(("nomes_folhas", f"conteúdo de folha desconhecido ({conteudo})."))
        elif not isinstance(nome, str):
            erros.append(("nomes_folhas", f"{conteudo}: o nome é texto."))
        else:
            try:
                nome.format(planta="", conteudo="")
            except (KeyError, IndexError, ValueError, AttributeError):
                erros.append(("nomes_folhas", f"{conteudo}: o nome usa campo desconhecido (use {{planta}} e "
                                              "{conteudo})."))
    for conteudo, lista in c.formatos_folhas.items():
        if conteudo not in CONTEUDOS_FOLHA:
            erros.append(("formatos_folhas", f"conteúdo de folha desconhecido ({conteudo})."))
        elif (not isinstance(lista, list) or not lista or any(f not in formatos_do_conteudo(conteudo) for f in lista)
              or len(set(lista)) != len(lista)):
            erros.append(("formatos_folhas", f"{conteudo}: formatos de {', '.join(formatos_do_conteudo(conteudo))}, "
                                             "sem repetir."))
    if not isinstance(c.arranjo_metalicas, dict) or not all(
            g in GRUPOS_METALICAS and isinstance(a, (list, tuple)) and len(a) == 2 and a[1] in FORMATOS_METALICAS.get(a[0], ())
            for g, a in c.arranjo_metalicas.items()):
        erros.append(("arranjo_metalicas", "folhas da estrutura metálica: uma por folha em A4, A3 ou A2, ou várias por folha em A2 ou A1."))
    for campo, nome in (("formato_minimo_vigas", "vigas"), ("formato_minimo_lajes", "lajes")):
        if getattr(c, campo) not in ("A1", "A2", "A3", "A4"):
            erros.append((campo, f"formato mínimo das folhas de {nome}: A1, A2, A3 ou A4."))
    return erros
