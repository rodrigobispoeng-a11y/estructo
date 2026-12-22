"""T.11d: conferência do edifício montado no TQS contra o de origem (`estructo.tqs.conferir_ida`).

A pasta do TQS é inventada no formato dos arquivos reais (LDF e listagem, como em `test_tqs_edificio_pasta`); nenhum
arquivo do TQS no repositório. Oráculos à mão, em cm (unidade do Modelador):
- PA: nó 1 (0; 0), retangular 20/20 com BASE 10,10 → centro (0; 0). PB no nó 2: (500; 0). PC: nó 3 (500; 400),
  circular Ø40 com BASE 10,5,0 → centro (500 − 10,5; 400) = (489,5; 400).
- VC1 de nó 1 a nó 2 pelo eixo, 20/50: eixo (0; 0) → (500; 0). LC1 nos nós 1-2-3-4, 12 cm.
- O edifício do Estructo de origem tem os mesmos elementos em m: PA centro (0; 0), PB (5; 0), PC (4,895; 4,00).
"""
from __future__ import annotations

import copy
from pathlib import Path

import pytest

from estructo.modelo import Edificio, Pavimento
from estructo.modelo.elementos import CargaAplicada, LancePilar, Laje, Pilar, Viga
from estructo.tqs import conferir_ida as ci
from estructo.tqs import ida
from estructo.tqs.edificio_pasta import importar, ler_pasta
from tests.test_tqs_edificio_pasta import LDF_BASE, _lst

LDF_COB = """GEOMETRIA
 1 0.0, 0.0
 2 500.0, 0.0
 3 500.0, 400.0
 4 0.0, 400.0
  VC1 EIXO 1PA 2PB
  PA 1 MOR
  PB 2 MOR
  PC 3 MOR
  LC1 GRE AREA 20.0 1 2 3 4 ANG 0.000
FIM
DIMENSOES
  VC1 S1 20.0/50.0
  PA R 20.000/20.000 BASE 10.000000,10.000000
  PB R 20.000/20.000 BASE 10.000000,10.000000
  PC C 40.000 BASE 10.500000,0.000000
  LC1 12.000
FIM
"""


def pasta_montada(raiz, ldf_cob=LDF_COB):
    raiz = raiz / "EDIF"
    for nome, ldf, linhas in (
            ("Fundacao", LDF_BASE, [" 0     Fundacao            .0          .0      1    NAS  TERREO\n"]),
            ("Cobertura", ldf_cob, [" 1     Cobertura          3.0         3.0      1    CON        \n"])):
        (raiz / nome).mkdir(parents=True)
        (raiz / nome / f"{nome}.LDF").write_bytes(ldf.encode("latin-1"))
        (raiz / nome / f"{nome}.LST").write_bytes(_lst("EDIF", nome, nome, linhas).encode("latin-1"))
    return raiz


def origem(pc=(4.895, 4.0)) -> Edificio:
    """O edifício do Estructo que foi enviado: «Fundação» com acento (o TQS grava «Fundacao»)."""
    fund = Pavimento("Fundação", cota=0.0, pe_direito=0.0, tipo="Fundação")
    cob = Pavimento("Cobertura", cota=3.0, pe_direito=3.0, tipo="Cobertura")
    fund.vigas.append(Viga("VB1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (5.0, 0.0)]))
    cob.vigas.append(Viga("VC1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (5.0, 0.0)]))
    cob.lajes.append(Laje("LC1", contorno=[(0, 0), (5, 0), (5, 4), (0, 4)], espessura=0.12))
    ed = Edificio("Origem", pavimentos=[fund, cob], fck=30.0)
    for nome, x, y, forma, b in (("PA", 0.0, 0.0, "Retangular", 0.20), ("PB", 5.0, 0.0, "Retangular", 0.20),
                                 ("PC", pc[0], pc[1], "Circular", 0.40)):
        ed.pilares.append(Pilar(nome, x=x, y=y, forma=forma, insercao="Centro", nasce_pavimento_id=fund.id,
                                morre_pavimento_id=cob.id, lances=[LancePilar(cob.id, b, b)]))
    return ed


def lido(tmp_path, **kw):
    e, _ = importar(ler_pasta(pasta_montada(tmp_path, **kw)), 30.0)
    return ida.pacote(e)


def test_montagem_igual_confere_e_pareia_planta_com_acento(tmp_path):
    res = ci.conferir(ida.pacote(origem()), lido(tmp_path))
    assert res.diferencas == [] and res.avisos == [] and res.confere
    assert res.conferidos == {"plantas": 2, "pilares": 3, "vigas": 2, "lajes": 1}
    assert ci.linhas(res)[1] == ("Resultado", "o lançamento no TQS confere com o Estructo (1 mm)")


def test_pilar_fora_do_lugar_por_5_mm(tmp_path):
    """PC no Estructo em (4,90; 4,00) m = (490; 400) cm; no TQS (489,5; 400): afastado 0,5 cm > 0,1 cm."""
    res = ci.conferir(ida.pacote(origem(pc=(4.90, 4.0))), lido(tmp_path))
    assert [d.texto() for d in res.diferencas] == [
        "Cobertura, PC: centro (cm), afastado 0,5 cm (490; 400) no Estructo, (489,5; 400) no TQS"]


def test_folga_de_1_mm(tmp_path):
    """0,8 mm de afastamento (4,89508 m) está dentro do item 1 das tolerâncias."""
    assert ci.conferir(ida.pacote(origem(pc=(4.89508, 4.0))), lido(tmp_path)).confere


def test_secao_espessura_e_elementos_que_faltam(tmp_path):
    """No TQS: PB 20/25, LC1 com 10 cm, VC1 não lançada e uma VC9 a mais. O PB mantém a BASE 10,10 (o canto a
    10 cm do nó), então o centro sobe de 25/2 − 10 = 2,5 cm: (500; 2,5)."""
    ldf = (LDF_COB.replace("  PB R 20.000/20.000", "  PB R 20.000/25.000").replace("  LC1 12.000", "  LC1 10.000")
           .replace("  VC1 EIXO 1PA 2PB", "  VC9 EIXO 1PA 2PB").replace("  VC1 S1", "  VC9 S1"))
    res = ci.conferir(ida.pacote(origem()), lido(tmp_path, ldf_cob=ldf))
    textos = [d.texto() for d in res.diferencas]
    assert "Cobertura, PB: seção (cm) 20 × 20 no Estructo, 20 × 25 no TQS" in textos
    assert "Cobertura, LC1: espessura (cm) 12 no Estructo, 10 no TQS" in textos
    assert "Cobertura, VC1: viga existe no Estructo, não existe no TQS" in textos
    assert "Cobertura, VC9: viga não existe no Estructo, existe no TQS" in textos
    assert "Cobertura, PB: centro (cm), afastado 2,5 cm (500; 0) no Estructo, (500; 2,5) no TQS" in textos
    assert len(textos) == 5 and res.conferidos["vigas"] == 1


def test_planta_transladada_e_cobrada_no_absoluto():
    """O DXF inserido em (1000; 500) cm na Cobertura: o vetor comum aos pilares é avisado uma vez e, por decisão do
    Eng. Rodrigo (27/11/2026, D-680), cada elemento deslocado continua como diferença: os três pilares (afastados
    √(1000² + 500²) = 1118,03 cm), o eixo da VC1 e o contorno da LC1."""
    a = ida.pacote(origem())
    b = copy.deepcopy(a)
    mover = lambda p: [p[0] + 1000.0, p[1] + 500.0]       # noqa: E731
    for pil in b["pilares"]:
        for lc in pil["lances"]:
            lc["centro"] = mover(lc["centro"])
    for pl in b["plantas"]:
        if pl["nome"] == "Cobertura":
            for v in pl["vigas"]:
                v["pontos"] = [mover(p) for p in v["pontos"]]
            for lj in pl["lajes"]:
                lj["contorno"] = [mover(p) for p in lj["contorno"]]
    res = ci.conferir(a, b)
    assert res.avisos == ["Cobertura: a planta inteira no TQS está transladada de (1000; 500) cm em relação à do "
                          "Estructo (DXF inserido fora da origem?); as posições são cobradas no absoluto (D-680)"]
    assert [(d.elemento, d.campo.split(",")[0]) for d in res.diferencas] == [
        ("PA", "centro (cm)"), ("PB", "centro (cm)"), ("PC", "centro (cm)"), ("VC1", "eixo"), ("LC1", "contorno")]
    assert "afastado 1118,03 cm" in res.diferencas[0].campo


def test_retangular_girado_90_e_viga_ao_contrario_sao_iguais():
    """20 × 40 a 0° = 40 × 20 a 90°; a viga lançada de B para A tem o mesmo eixo."""
    a = ida.pacote(origem())
    b = copy.deepcopy(a)
    a["pilares"][0]["lances"][0].update(b=20.0, h=40.0, angulo=0.0)
    b["pilares"][0]["lances"][0].update(b=40.0, h=20.0, angulo=90.0)
    b["plantas"][1]["vigas"][0]["pontos"].reverse()
    assert ci.conferir(a, b).confere
    b["pilares"][0]["lances"][0].update(angulo=0.0)
    assert [d.campo for d in ci.conferir(a, b).diferencas] == ["seção (cm)"]


def test_eixo_da_viga_e_cargas():
    """VC1 no TQS com o fim em (500; 2) cm: afastamento 2 cm. Carga da laje G 0,5 tf/m² no Estructo e 0,4 no TQS;
    carga da viga Q 1 tf/m só no Estructo."""
    ed = origem()
    cob = ed.pavimentos[1]
    cob.lajes[0].cargas.append(CargaAplicada("Permanente", 0.5 * 9.80665))
    cob.vigas[0].cargas.append(CargaAplicada("Variável", 9.80665))
    a = ida.pacote(ed)
    b = copy.deepcopy(a)
    b["plantas"][1]["vigas"][0]["pontos"][1] = [500.0, 2.0]
    b["plantas"][1]["vigas"][0]["cargas"] = []
    b["plantas"][1]["lajes"][0]["cargas"] = {"G": 0.4}
    assert [d.texto() for d in ci.conferir(a, b).diferencas] == [
        "Cobertura, VC1: eixo 2 pontos no Estructo, 2 pontos, afastado até 2 cm no TQS",
        "Cobertura, VC1: carga linear Q (tf/m) 1 no Estructo, 0 no TQS",
        "Cobertura, LC1: carga G (tf/m²) 0,5 no Estructo, 0,4 no TQS"]


def test_plantas_pela_ordem_quando_nenhum_nome_bate():
    a = ida.pacote(origem())
    b = copy.deepcopy(a)
    b["plantas"][0]["nome"], b["plantas"][1]["nome"] = "FUNDAC", "COB"
    for pil in b["pilares"]:
        pil["nasce"], pil["morre"] = "FUNDAC", "COB"
        pil["lances"][0]["planta"] = "COB"
    res = ci.conferir(a, b)
    assert res.confere
    assert res.avisos == ["nenhum nome de planta bate; plantas pareadas pela ordem de baixo para cima: "
                          "Fundação = FUNDAC, Cobertura = COB"]


def test_translacao_so_com_vetor_comum():
    assert ci.translacao([((0, 0), (10, 5)), ((100, 0), (110, 5))]) == (10, 5)
    assert ci.translacao([((0, 0), (10, 5)), ((100, 0), (111, 5))]) is None
    assert ci.translacao([((0, 0), (0.05, 0))]) is None
    assert ci.afastamento_dos_eixos([(0, 0), (500, 0)], [(500, 0), (250, 0), (0, 0)]) == pytest.approx(0.0)


def test_comando_conferir_a_montagem(qtbot, tmp_path):
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    cm_ = janela.comandos_modelador
    mostrado = []
    cm_.mostrar_consulta = lambda titulo, linhas, nota="": mostrado.append((titulo, linhas, nota))
    assert cm_.conferir_montagem_tqs() is False                       # sem projeto: só o aviso
    ed = origem(pc=(4.90, 4.0))
    janela.definir_projeto(Projeto(obra=Obra("x"), edificios=[ed]))
    pasta = pasta_montada(tmp_path)
    cm_.pedir_importacao_tqs = lambda fck: (ler_pasta(pasta), "EDIF", 30.0)
    assert cm_.conferir_montagem_tqs() is False                       # o PC está 5 mm fora
    titulo, linhas, nota = mostrado[-1]
    assert titulo == "Conferir montagem no TQS: Origem"
    assert ("Resultado", "1 diferenças") in linhas and "Nada foi gravado na pasta do TQS" in nota
    assert len(janela.projeto.edificios) == 1                         # não cria edifício
    ed.pilares[2].x = 4.895
    assert cm_.conferir_montagem_tqs() is True
    cm_.pedir_importacao_tqs = lambda fck: None                       # cancelado
    assert cm_.conferir_montagem_tqs() is False


def test_trazer_do_tqs_sem_procurar_pastas(qtbot, tmp_path):
    """Enviar ao TQS grava a pasta da ida; o script do TQS grava nela o tqs_edificio.json; «Trazer resultados» acha tudo
    sozinho, confere a montagem e abre a comparação na pasta do edifício montado."""
    import json
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal, configuracoes_do_usuario
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    cm_ = janela.comandos_modelador
    mostrado, comparou = [], []
    cm_.mostrar_consulta = lambda titulo, linhas, nota="": mostrado.append(linhas)
    cm_.comparar_tqs = lambda: comparou.append(str(configuracoes_do_usuario().value("tqs/pasta_resultados")))
    cm_.escolher_pasta_trazer = lambda: ""
    janela.definir_projeto(Projeto(obra=Obra("x"), edificios=[origem()]))
    destino = Path(cm_.enviar_ao_tqs(str(tmp_path / "ida")))
    assert cm_.trazer_do_tqs() is False                                # ainda não montado: pede a pasta, cancelado
    pasta = pasta_montada(tmp_path)
    (destino / "tqs_edificio.json").write_text(json.dumps(
        {"formato": "estructo-tqs-montado", "edificio": "EDIF", "pasta": str(pasta), "processado": True}),
        encoding="utf-8")
    globais = []
    janela.processar_global = lambda grupos, titulo, e: globais.append(grupos) or "feito"   # sem o do Estructo
    assert cm_.trazer_do_tqs() is True
    assert ("Resultado", "o lançamento no TQS confere com o Estructo (1 mm)") in mostrado[-1]
    assert comparou == [str(pasta)]
    assert globais == [("formas", "grelhas", "portico", "vigas", "pilares", "fundacoes")]   # roda o global antes


def test_carga_mostrada_com_tres_casas():
    """1ª rodada na V26 (29/11/2026): 1 kN/m² = 0,101972 tf/m² no Estructo e 0,10 no LDF do TQS saía como
    «0,1 vs 0,1». Com três casas a diferença aparece: 0,102 contra 0,1."""
    a = ida.pacote(origem())
    b = copy.deepcopy(a)
    a["plantas"][1]["lajes"][0]["cargas"] = {"G": 1.0 / 9.80665}
    b["plantas"][1]["lajes"][0]["cargas"] = {"G": 0.10}
    assert [d.texto() for d in ci.conferir(a, b).diferencas] == [
        "Cobertura, LC1: carga G (tf/m²) 0,102 no Estructo, 0,1 no TQS"]


def test_processado_no_tqs_depois_da_montagem(tmp_path):
    """1ª rodada na V26 (29/11/2026): o .bat gravou `processado: false`, e o processamento foi feito depois à mão no
    TQS. Oráculo pelas datas dos arquivos: LDF de planta mais novo que o tqs_edificio.json e sem ERROS.TXT depois
    dele → processado; LDF antigo, ou ERROS.TXT depois do LDF → não."""
    import os
    raiz = tmp_path / "TQS" / "EDIF"
    (raiz / "Tipo").mkdir(parents=True)
    arq = tmp_path / "ida" / "tqs_edificio.json"
    arq.parent.mkdir()
    arq.write_text("{}", encoding="utf-8")
    os.utime(arq, (1000, 1000))
    ldf = raiz / "Tipo" / "Tipo.LDF"
    ldf.write_text("", encoding="utf-8")
    os.utime(ldf, (900, 900))
    assert not ci.processado_no_tqs(arq, raiz)                     # LDF da montagem, antes do json
    os.utime(ldf, (1200, 1200))
    assert ci.processado_no_tqs(arq, raiz)
    erros = raiz / "ERROS.TXT"
    erros.write_text("erro", encoding="utf-8")
    os.utime(erros, (1300, 1300))
    assert not ci.processado_no_tqs(arq, raiz)                     # parou com erro
    os.utime(erros, (1100, 1100))
    assert ci.processado_no_tqs(arq, raiz)                         # erro antigo, processado de novo depois
    assert not ci.processado_no_tqs(arq, tmp_path / "nao-existe")
