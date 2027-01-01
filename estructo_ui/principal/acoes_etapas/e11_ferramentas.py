"""Ações dos comandos: etapa 11, «Ferramentas».

I1 da revisão do código (10/12/2026): cada etapa registra os seus comandos num arquivo seu, e
`JanelaPrincipal._ligar_comandos` só percorre as listas; comando novo não toca mais a janela principal. Cada linha:
(id do comando, nome do método da janela) ou (id, função que recebe a janela)."""
from __future__ import annotations

ACOES = (
    ("janela.restaurar_layout", "restaurar_layout_padrao"),
    ("ver.tema", "trocar_tema"),  # D.2M
    ("calculadora.mef", "abrir_calculadora_mef"),  # MF.3
    ("calculadora.bloco", "abrir_calculadora_bloco"),  # P.12c
    ("calculadora.sapata", "abrir_calculadora_sapata"),  # P.12b1
    ("calculadora.alavanca", "abrir_calculadora_alavanca"),  # P.12b2
    ("calculadora.muro", "abrir_calculadora_muro"),  # P.12b3
    ("calculadora.reservatorio", "abrir_calculadora_reservatorio"),  # RS.3
    ("calculadora.puncao", "abrir_calculadora_puncao"),  # P.12b4
    ("calculadora.estaca", "abrir_calculadora_estaca"),  # P.12c-estaca
    ("calculadora.molas", "abrir_calculadora_molas"),  # P.12e4
    ("calculadora.laje", "abrir_calculadora_laje"),  # P.12c-laje
    ("calculadora.escada", "abrir_calculadora_escada"),  # P.12c-escada
    ("calculadora.escada_especial", "abrir_escadas_especiais"),  # K.9d2
    ("calculadora.chumbamento", "abrir_calculadora_chumbamento"),  # FR.8
    ("calculadora.consolo", "abrir_calculadora_consolo"),  # P.12e1
    ("calculadora.calice", "abrir_calculadora_calice"),  # PRE.14
    ("calculadora.dente", "abrir_calculadora_dente"),  # PRE.12
    ("calculadora.ligacao", "abrir_calculadora_ligacao"),  # PRE.6c
    ("calculadora.furo_viga", "abrir_calculadora_furo_viga"),  # P.12e2
    ("calculadora.vento", "abrir_calculadora_vento"),  # VN.1
    ("calculadora.perfil_metalico", "abrir_calculadora_perfil_metalico"),  # MET.5
    ("calculadora.ligacao_metalica", "abrir_calculadora_ligacao_metalica"),  # MET.13
    ("calculadora.travessas", "abrir_calculadora_travessas"),  # MET.14l2g
    ("calculadora.viga", "abrir_calculadora_viga"),  # V.13b (D-289)
    ("calculadora.viga_protendida", lambda j: j.abrir_calculadora_protendida("viga")),  # W.10
    ("calculadora.laje_protendida", lambda j: j.abrir_calculadora_protendida("laje")),  # W.10
    ("calculadora.pilar", "abrir_calculadora_pilar"),  # U.12e
    ("calculadora.unidades", "abrir_conversor_unidades"),  # P.12e3
    ("calculadora.secao_obliqua", "abrir_secao_obliqua"),  # U.12f1
    ("janela.paineis", "_mostrar_menu_paineis"),
    ("ferramentas.medir", "medir_distancia"),
    ("ferramentas.estilos_planta", "editar_estilos_planta"),  # 10/11/2026 05h11
    ("ferramentas.blocos", "gerenciar_detalhes_tipicos"),
    ("ver.minimizar_ribbon", lambda j: j.minimizar_ribbon()),  # D.2R
    ("ver.area_maxima", "area_maxima"),
    ("ferramentas.compactar", lambda j: j.compactar_modelo()),  # FER-01 (H.5)
    ("ferramentas.restaurar", lambda j: j.restaurar_modelo()),
    ("ferramentas.versoes", lambda j: j.abrir_versoes_anteriores()),  # 28/11/2026
    ("ferramentas.limpar_edificio", lambda j: j.limpar_edificio()),  # 22/11/2026, D-459
)
