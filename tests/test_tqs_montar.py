"""T.11e: script de montagem no TQS V26 (`tools/tqs_ponte/montar_no_tqs.py`).

Sem o pacote `TQS`: o plano é puro e a execução é conferida com módulos falsos que registram as chamadas. Oráculos à
mão sobre o edifício de `test_tqs_ida.edificio_exemplo` (unidades do Modelador, cm e tf):
- P1 tem lance 20 × 40 no Tipo e 20 × 30 na Cobertura, inserido pelo canto 1 em (100; 200): centros (110; 220) e
  (110; 215). Dois lançamentos: Fundação–Tipo (a planta de nascimento entra no primeiro trecho) e Cobertura.
- P2 circular Ø30 em (500; 0), Fundação–Tipo.
- V1 no Tipo: eixo (0; −7) → (500; −7), 14/50, G 1 tf/m. L1: ponto (100; 200), 12 cm, G 2 tf/m² e Q 1,5 tf/m² no
  caso 1; o 0,5 tf/m² do caso «Paredes» (permanente) no caso de grelha 2 (PB.1, 05/12/2026: o caso do usuário não é
  mais somado no caso 1, pedido do Eng. Rodrigo de ponte «sem perda de dados»; os valores à mão são os mesmos, só o
  caso em que o 0,5 entra mudou). Carga C1: FZ 10 tf permanente em (300; 300).
"""
from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from estructo.tqs import ida
from tests.test_tqs_ida import edificio_exemplo

RAIZ = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("montar_no_tqs", RAIZ / "tools" / "tqs_ponte" / "montar_no_tqs.py")
mt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mt)


def _plano():
    return mt.plano(ida.pacote(edificio_exemplo()))


def test_numero_e_titulo():
    assert mt.numero_e_titulo("P12", "P") == (12, "")
    assert mt.numero_e_titulo("p3", "P") == (3, "")
    assert mt.numero_e_titulo("P12A", "P") == (0, "P12A")
    assert mt.numero_e_titulo("VB1", "V") == (0, "VB1")


def test_plantas_e_pilares_em_trechos_de_mesma_secao():
    ops, _ = _plano()
    assert [op[1:5] for op in ops if op[0] == "planta"] == [
        ("Fundação", 0.0, 1, 1), ("Tipo", 3.0, 7, 2), ("Cobertura", 3.0, 8, 1)]   # D-1177: pelas cotas (test_tqs_ida)
    pilares = [op for op in ops if op[0] == "pilar"]
    assert [(op[2], op[5], op[6], op[7], op[10], op[11]) for op in pilares] == [
        ("P1", "R", 20.0, 40.0, "Fundação", "Tipo"), ("P1", "R", 20.0, 30.0, "Cobertura", "Cobertura"),
        ("P2", "C", 30.0, 30.0, "Fundação", "Tipo")]
    assert pilares[0][9] == pytest.approx((110.0, 220.0)) and pilares[1][9] == pytest.approx((110.0, 215.0))
    assert pilares[0][1] == "Fundação" and pilares[0][3] == 1           # lançado na 1ª planta do trecho, número 1


def test_viga_laje_e_cargas_no_caso_1():
    ops, _ = _plano()
    viga = next(op for op in ops if op[0] == "viga")
    assert viga[1:3] == ("Tipo", "V1") and viga[5] == (pytest.approx((0.0, -7.0)), pytest.approx((500.0, -7.0)))
    assert viga[6:] == (14.0, 50.0, 0.0, pytest.approx(1.0), 0.0, ())
    laje = next(op for op in ops if op[0] == "laje")
    assert laje[5] == pytest.approx((100.0, 200.0)) and laje[6] == 12.0
    assert laje[8:10] == (pytest.approx(2.0), pytest.approx(1.5)) and laje[10] is None      # maciça: sem nervura
    assert laje[11] == (("", 5, pytest.approx(0.5), 0.0),)              # «Paredes», caso 5 (D-1111, rodada PB.1)
    conc = next(op for op in ops if op[0] == "carga_concentrada")
    assert conc[2] == pytest.approx((300.0, 300.0)) and conc[3:] == (pytest.approx(10.0), 0.0, ())


def test_texto_do_ensaio():
    texto = mt.texto_do_plano(*_plano())
    assert "PLANTA Tipo: pé-direito 3 m, classe 7, 2 repetição(ões)" in texto
    assert "  Tipo: viga V1 14/50 cm, (0; -7) → (500; -7), G 1 Q 0 tf/m" in texto


def test_main_em_ensaio_nao_importa_o_tqs(tmp_path, capsys):
    arq = tmp_path / "ida.json"
    arq.write_text(json.dumps(ida.pacote(edificio_exemplo())), encoding="utf-8")
    assert mt.main([str(arq)]) == 0
    saida = capsys.readouterr().out
    assert "Edifício novo: EST-IDA" in saida and "ENSAIO: nada foi gravado" in saida


def test_pacote_errado():
    with pytest.raises(ValueError):
        mt.plano({"formato": "outro"})


class _Gravador:
    """Objeto falso: atributos viram filhos, atribuições e chamadas são registradas."""

    def __init__(self, log, nome="tqs"):
        object.__setattr__(self, "_log", log)
        object.__setattr__(self, "_nome", nome)
        object.__setattr__(self, "_filhos", {})

    def __getattr__(self, k):
        filhos = object.__getattribute__(self, "_filhos")
        if k not in filhos:
            filhos[k] = _Gravador(self._log, f"{self._nome}.{k}")
        return filhos[k]

    def __setattr__(self, k, v):
        self._log.append((f"{self._nome}.{k}", "=", v))

    def __call__(self, *a):
        self._log.append((self._nome, a))
        if self._nome.endswith("GetWindLoadParametersNBR"):
            return (30.0, 1.0, 2, 1.0, 1, 4)                                # V0, S1, rugosidade, S3, classe, 4 casos
        if self._nome.endswith("ColumnNumSections"):                      # 1 + seções criadas até aqui
            return 1 + sum(1 for c in self._log if c[0].endswith("ColumnCreateSection") and len(c) == 2)
        return self if self._nome.endswith(("GetFloor", "GetLoad", "CreateColumn", "ColumnCreateSection",
                                            "ColumnGetSection", "CreateSlabMould")) else 0   # objetos; o resto, 0


def test_montador_chama_o_pacote_tqs(tmp_path):
    log: list = []
    raiz = tmp_path / "TQS"
    raiz.mkdir()
    ed = _Gravador(log, "ed")
    B = SimpleNamespace(BuildingRoot=lambda: str(raiz), Building=lambda nomodelo="": ed, PORTICO_HORVER=3)
    modelo = _Gravador(log, "mod")
    M = SimpleNamespace(Model=lambda: modelo, COLUMNTYPE_R=0, COLUMNTYPE_C=3, COLUMNSTART_NASCEDIRT=0, COLUMNSTART_NASCEPIFU=2,
                        COLUMNUSE_COMPRESSAO=0, COLUMNUSE_TIRANTE=4, TPLOAD_CARVIG=0, TPLOAD_CARLAJ=1,
                        TPLOAD_FORCFX=2, TPLOAD_FORCFY=3, TPLOAD_FORCFZ=4, TPLOAD_FORCMX=5, TPLOAD_FORCMY=6,
                        TPLOAD_CARLIN=12, SLABTYPE_MACICA=0, TYPE_VIGAS=1)
    ops, _ = _plano()
    m = mt.Montador(B, M, log=lambda s: None)
    m.edificio("EST-IDA", "MODELO-PADRÃO-ESTRUCTO", [op for op in ops if op[0] == "planta"])
    m.modelo([op for op in ops if op[0] != "planta"])
    chamadas = [c for c in log if len(c) == 2]
    assert ("ed.file.Open", ("MODELO-PADRÃO-ESTRUCTO",)) in chamadas
    assert ("ed.floorsplan.CreateAbove", ("Tipo", 3.0, 7)) in chamadas
    assert ("ed.floorsplan.SetRepetition", (1, 2)) in chamadas
    assert ("ed.file.SaveAs", ("EST-IDA",)) in chamadas
    # D-658 (decidida em 27/11/2026): modelo IV e vento desligado (zero casos), antes de salvar
    assert ("ed.model.structuralModel", "=", 3) in log
    assert ("ed.loads.windloads.SetWindLoadParametersNBR", (30.0, 1.0, 2, 1.0, 1, 0)) in chamadas
    assert chamadas.index(("ed.loads.windloads.SetWindLoadParametersNBR", (30.0, 1.0, 2, 1.0, 1, 0))) < \
        chamadas.index(("ed.file.SaveAs", ("EST-IDA",)))
    assert ("mod.floors.GetFloor.create.CreateColumn", (pytest.approx(110.0), pytest.approx(220.0))) in chamadas
    assert ("mod.floors.GetFloor.create.CreateBeam", (((0.0, -7.0), (500.0, -7.0)),)) in chamadas
    assert ("mod.floors.GetFloor.create.CreateSlab", (100.0, 200.0, 0.0)) in chamadas
    assert ("mod.current.globalColumnData.columnData.columnGeometry.sectionType", "=", 3) in log   # P2 circular
    assert ("mod.floors.GetFloor.current.floorBeamData.beamInsertion.insertBy", "=", 2) in log   # pelo eixo
    assert chamadas[-2:] == [("mod.file.Save", ()), ("mod.file.Close", ())]
    # 1ª rodada na V26, 29/11/2026: o TQS renumerava os pilares (P2..P17) e lançava o trecho de cima como pilar novo.
    # Agora: número travado nos dados atuais E no pilar criado; um pilar só, com uma seção por trecho.
    assert ("mod.current.globalColumnData.columnData.columnIdent.renumerable", "=", 0) in log
    assert ("mod.floors.GetFloor.create.CreateColumn.columnIdent.objectNumber", "=", 1) in log
    assert ("mod.floors.GetFloor.create.CreateColumn.columnIdent.renumerable", "=", 0) in log
    assert len([c for c in chamadas if c[0] == "mod.floors.GetFloor.create.CreateColumn"]) == 2    # P1 e P2
    assert ("mod.floors.GetFloor.current.floorColumnData.columnFloorNames.EnterFloor", (1, "Cobertura")) in chamadas
    assert ("mod.floors.GetFloor.create.CreateColumn.ColumnCreateSection", (1, "Cobertura")) in chamadas
    # última planta das duas seções gravada: a de baixo até o Tipo, a nova até a Cobertura
    assert ("mod.floors.GetFloor.create.CreateColumn.ColumnGetSection.sectionLastFloor", "=", "Tipo") in log
    assert ("mod.floors.GetFloor.create.CreateColumn.ColumnCreateSection.sectionLastFloor", "=", "Cobertura") in log
    sec = "mod.floors.GetFloor.create.CreateColumn.ColumnCreateSection"
    assert (f"{sec}.columnGeometry.sectionH1", "=", 30.0) in log                 # P1 20 × 30 na Cobertura
    assert (f"{sec}.insertionY", "=", pytest.approx(215.0)) in log
    assert any(c[0].endswith("CreateColumn.ColumnSectionUpdateGeometry") for c in chamadas)
    inicios = [c[2] for c in log if c[0] == "mod.current.globalColumnData.columnData.columnStarts"]
    assert inicios == [0, 0]                                # P1 e P2 nascem no solo


def test_montador_recusa_edificio_existente(tmp_path):
    (tmp_path / "EST-IDA").mkdir()
    B = SimpleNamespace(BuildingRoot=lambda: str(tmp_path), Building=lambda nomodelo="": None)
    with pytest.raises(FileExistsError):
        mt.Montador(B, None).edificio("EST-IDA", "", [])


# --- T.11f: processamento em lote, ligação das pastas e o .bat -------------------------------------------------------

def test_processar_em_lote_pelo_gerenciador():
    """TaskFolder do edifício (pasta Espacial) e o processamento global com vigas dimensionadas (RELGER), pilares
    (LISPIL) e fundações (BLOCO.LST): as listagens que o «Comparar resultados» lê."""
    chamadas = []

    class Job:
        def EnterTask(self, t):
            chamadas.append(t)

        def Execute(self):
            chamadas.append("Execute")

    class TaskFolder:
        FOLDER_FRAMES = 0

        def __init__(self, nome, tipo):
            self.args = (nome, tipo)

    class TaskGlobalProc:
        def __init__(self, **kw):
            self.kw = kw
    mt.processar(SimpleNamespace(Job=Job, TaskFolder=TaskFolder, TaskGlobalProc=TaskGlobalProc), "EST-IDA")
    assert chamadas[0].args == ("EST-IDA", 0) and chamadas[-1] == "Execute"
    kw = chamadas[1].kw
    assert (kw["beams"], kw["columns"], kw["foundations"], kw["frameAnalysis"], kw["gridAnalysis"]) == (2, 1, 1, 1, 1)


def test_main_tudo_monta_processa_e_liga_as_pastas(tmp_path, monkeypatch):
    arq = tmp_path / "ida" / "ida.json"
    arq.parent.mkdir()
    arq.write_text(json.dumps(ida.pacote(edificio_exemplo())), encoding="utf-8")
    raiz = tmp_path / "TQS"
    raiz.mkdir()
    feito = []
    B = SimpleNamespace(BuildingRoot=lambda: str(raiz))
    monkeypatch.setattr(mt, "importar_tqs", lambda: (B, None, "exec"))
    monkeypatch.setattr(mt.Montador, "edificio", lambda self, nome, modelo, pl, analise=None, criterios=(): feito.append(("edificio", nome, modelo)))
    monkeypatch.setattr(mt.Montador, "modelo", lambda self, ops: feito.append(("modelo", len(ops))))
    monkeypatch.setattr(mt, "processar", lambda TQSExec, nome, pasta: feito.append(("processar", TQSExec, nome)))
    monkeypatch.chdir(tmp_path)
    assert mt.main([str(arq.relative_to(tmp_path)), "--tudo"]) == 0
    assert feito[0] == ("edificio", "EST-IDA", "MODELO-PADRÃO-ESTRUCTO") and feito[2] == ("processar", "exec", "EST-IDA")
    ligado = json.loads((arq.parent / "tqs_edificio.json").read_text(encoding="utf-8"))
    assert ligado["pasta"] == str(raiz / "EST-IDA") and ligado["processado"] is True
    assert ligado["formato"] == "estructo-tqs-montado"


def test_bat_em_ascii_com_crlf_ensaio_e_tudo():
    from estructo.tqs.ida_roteiro import script_bat
    bat = script_bat()
    bat.encode("ascii")
    assert bat.endswith("\r\n") and "\n" not in bat.replace("\r\n", "")
    assert 'set "PY=%TQS_PYTHON%"' in bat
    assert '"%PY%" montar_no_tqs.py ida.json\r\n' in bat and '"%PY%" montar_no_tqs.py ida.json --tudo' in bat
    assert bat.index("ida.json\r\n") < bat.index("choice /c SN /m \"Criar") < bat.index("--tudo")    # ensaio, pergunta, monta


def test_bat_acha_o_python_da_v26_e_instala_o_pacote():
    """D-682, conferido na V26.8.42 (28/11): sem python.exe próprio; Python313 do usuário e o .whl de TQSW\\EXEC\\Python."""
    from estructo.tqs.ida_roteiro import script_bat
    bat = script_bat()
    py313 = r'if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python313\python.exe"'
    assert py313 in bat and bat.index(py313) < bat.index("Python312") < bat.index("py -3")
    assert bat.index("TQS_PYTHON") < bat.index(py313)                               # a variável manda
    assert '"%PY%" -c "import TQS"' in bat and r'"C:\TQSW\EXEC\Python\tqs-*.whl"' in bat
    assert '"%PY%" -m pip install --user "%WHL%"' in bat
    # instalar o pacote é perguntado e vem antes do ensaio; recusar não monta nada
    assert bat.index("import TQS") < bat.index("pip install") < bat.index('"%PY%" montar_no_tqs.py ida.json\r\n')
    assert bat.index("choice /c SN /m \"Instalar") < bat.index("pip install")


def test_main_liga_as_pastas_mesmo_se_o_tqs_mudar_a_pasta_atual(tmp_path, monkeypatch):
    """1ª rodada na V26 (28/11/2026): o pacote TQS muda a pasta atual para a do último pavimento, e o
    tqs_edificio.json, pedido por caminho relativo, foi gravado em «Reservatório» em vez de ao lado do ida.json."""
    arq = tmp_path / "ida" / "ida.json"
    arq.parent.mkdir()
    arq.write_text(json.dumps(ida.pacote(edificio_exemplo())), encoding="utf-8")
    raiz = tmp_path / "TQS"
    (raiz / "EST-IDA" / "Reservatório").mkdir(parents=True)
    monkeypatch.setattr(mt, "importar_tqs", lambda: (SimpleNamespace(BuildingRoot=lambda: str(raiz)), None, "exec"))
    monkeypatch.setattr(mt.Montador, "edificio", lambda self, nome, modelo, pl, analise=None, criterios=(): None)
    monkeypatch.setattr(mt.Montador, "modelo", lambda self, ops: os.chdir(raiz / "EST-IDA" / "Reservatório"))
    monkeypatch.setattr(mt, "processar", lambda TQSExec, nome, pasta: None)
    monkeypatch.chdir(arq.parent)
    assert mt.main(["ida.json", "--tudo"]) == 0
    assert (arq.parent / "tqs_edificio.json").is_file()
    assert not (raiz / "EST-IDA" / "Reservatório" / "tqs_edificio.json").exists()


def test_processar_entra_na_raiz_e_le_o_erro_do_gerenciador(tmp_path, monkeypatch):
    """O GERENCIADOR.DAT vai para a raiz do edifício novo; o ERROS.TXT gravado na rodada vira o erro devolvido."""
    raiz = tmp_path / "EST-IDA"
    (raiz / "Reservatório").mkdir(parents=True)
    monkeypatch.chdir(raiz / "Reservatório")
    vista = []

    class Job:
        def EnterTask(self, t):
            pass

        def Execute(self):
            vista.append(Path.cwd())
            (Path.cwd() / "ERROS.TXT").write_bytes("Erro na extração gráfica de formas".encode("cp1252"))

    class TaskFolder:
        FOLDER_FRAMES = 0

        def __init__(self, *a):
            pass

    TQSExec = SimpleNamespace(Job=Job, TaskFolder=TaskFolder, TaskGlobalProc=lambda **kw: kw)
    assert mt.processar(TQSExec, "EST-IDA", str(raiz)) == "Erro na extração gráfica de formas"
    assert vista == [raiz]


def test_erro_antigo_nao_conta(tmp_path):
    (tmp_path / "ERROS.TXT").write_text("erro de outra rodada", encoding="cp1252")
    os.utime(tmp_path / "ERROS.TXT", (1000, 1000))
    assert mt.erro_do_processamento(tmp_path, 2000) is None
    assert mt.erro_do_processamento(tmp_path, 500) == "erro de outra rodada"


def test_main_avisa_quando_o_processamento_para(tmp_path, monkeypatch, capsys):
    arq = tmp_path / "ida" / "ida.json"
    arq.parent.mkdir()
    arq.write_text(json.dumps(ida.pacote(edificio_exemplo())), encoding="utf-8")
    monkeypatch.setattr(mt, "importar_tqs", lambda: (SimpleNamespace(BuildingRoot=lambda: str(tmp_path)), None, "x"))
    monkeypatch.setattr(mt.Montador, "edificio", lambda self, nome, modelo, pl, analise=None, criterios=(): None)
    monkeypatch.setattr(mt.Montador, "modelo", lambda self, ops: None)
    monkeypatch.setattr(mt, "processar", lambda TQSExec, nome, pasta: "FXEXTME.EXE parou")
    assert mt.main([str(arq), "--tudo"]) == 2
    assert "PROCESSAMENTO NO TQS PAROU COM ERRO" in capsys.readouterr().out
    assert json.loads((arq.parent / "tqs_edificio.json").read_text(encoding="utf-8"))["processado"] is False


# --- D-990: cruzamentos de vigas (1ª rodada na V26: os da V20 ficaram pendentes) -------------------------------------

def _viga(nome, a, b, h=40.0, apoios=(), largura=15.0):
    return {"nome": nome, "pontos": [list(a), list(b)], "b": largura, "h": h, "apoios": list(apoios)}


def test_cruzamentos_so_leva_o_apoio_escolhido():
    """Decisões do Eng. Rodrigo por cartão: o apoio escolhido no Estructo vai (D-990, 28/11); X sem escolha: a mais alta
    recebe a mais baixa, com aviso (D-991, 29/11); em T a
    viga que termina apoia na que passa (3ª rodada na V26, 29/11: o TQS deixava o T indefinido); L e encontro dentro
    de pilar ficam com o TQS. Oráculo à mão (cm):
    - VA (0; 0)→(1000; 0) e VB (500; −500)→(500; 500) cruzam em X em (500; 0); VB apoia em VA por escolha.
    - VC (0; 300)→(1000; 300), h 60, cruza VB (h 40) em (500; 300) em X, sem escolha → VC recebe VB (D-991), aviso.
    - VC cruza VE (h 40) em (200; 300) em X, sem escolha → VC recebe VE (D-991), aviso.
    - VD (800; 0)→(800; 300): pontas sobre VA e VC (T) → VD apoia em VA em (800; 0) e em VC em (800; 300).
    - VE (200; −100)→(200; 400) cruza VA em (200; 0), dentro do pilar de centro (200; 0) e raio 25 → nada."""
    vigas = [_viga("VA", (0, 0), (1000, 0)), _viga("VB", (500, -500), (500, 500), apoios=["VA"]),
             _viga("VC", (0, 300), (1000, 300), h=60.0), _viga("VD", (800, 0), (800, 300)),
             _viga("VE", (200, -100), (200, 400))]
    avisos = []
    saida = mt.cruzamentos(vigas, "Tipo", avisos, [(200.0, 0.0, 25.0)])
    assert saida == [(500.0, 0.0, "VA", "VB"), (800.0, 0.0, "VA", "VD"), (500.0, 300.0, "VC", "VB"),
                     (800.0, 300.0, "VC", "VD"), (200.0, 300.0, "VC", "VE")]
    assert avisos == ["Tipo: cruzamento VB × VC em (500; 300) sem apoio escolhido no Estructo; VC (mais alta) recebe VB "
                      "(D-991)",
                      "Tipo: cruzamento VC × VE em (200; 300) sem apoio escolhido no Estructo; VC (mais alta) recebe VE "
                      "(D-991)"]


def test_cruzamento_x_sem_escolha_desempata_pela_rigidez_e_vigas_iguais_ficam_pendentes():
    """D-991: mesma altura (40) → recebe a de maior b·h³ (20 × 40³ = 1 280 000 > 15 × 40³ = 960 000); vigas iguais
    (15/40 × 15/40) → pendente, com aviso."""
    avisos = []
    saida = mt.cruzamentos([_viga("VA", (0, 0), (1000, 0)), _viga("VB", (500, -500), (500, 500), largura=20.0)],
                           "Tipo", avisos)
    assert saida == [(500.0, 0.0, "VB", "VA")]
    avisos = []
    assert mt.cruzamentos([_viga("VA", (0, 0), (1000, 0)), _viga("VB", (500, -500), (500, 500))], "Tipo", avisos) == []
    assert avisos == ["Tipo: cruzamento VA × VB em (500; 0) sem apoio escolhido no Estructo e vigas iguais; defina no "
                      "TQS quem recebe quem"]


def test_cruzamentos_do_edificio_exemplo_sao_os_da_v20():
    """No edifício-exemplo, os únicos cruzamentos em X fora de pilar são os da V20 (15/60) com a V5 e a V6 (15/40) na
    Cobertura, os que o Eng. Rodrigo teve de definir à mão no TQS. Pela D-991 a V20, mais alta, recebe as duas."""
    from estructo.modelo import arquivo
    pac = ida.pacote(arquivo.abrir(RAIZ / "exemplos" / "Edificio-exemplo-3D.estr").edificios[0])
    _, avisos = mt.plano(json.loads(json.dumps(pac)))
    cruz = sorted(a for a in avisos if "cruzamento" in a)
    assert cruz == ["Cobertura: cruzamento V5 × V20 em (450; 750) sem apoio escolhido no Estructo; V20 (mais alta) "
                    "recebe V5 (D-991)",
                    "Cobertura: cruzamento V6 × V20 em (950; 750) sem apoio escolhido no Estructo; V20 (mais alta) "
                    "recebe V6 (D-991)"]


def test_montador_marca_o_no_do_cruzamento():
    M = SimpleNamespace(TYPE_VIGAS=1, BEAMCROSSING_INDEFINIDO=0, BEAMCROSSING_CRUZAMENTO=2, BEAMCROSSING_RECEBE=3,
                        BEAMCROSSING_APOIAVIGA=4)
    nos = {"VA": [SimpleNamespace(nodeX=0.0, nodeY=0.0, crossingType=0),
                  SimpleNamespace(nodeX=500.2, nodeY=0.0, crossingType=2),
                  SimpleNamespace(nodeX=1000.0, nodeY=0.0, crossingType=0)],          # «N»: ponta da VC (T)
           "VB": [SimpleNamespace(nodeX=500.0, nodeY=0.1, crossingType=2),
                  SimpleNamespace(nodeX=500.0, nodeY=300.0, crossingType=2)]}
    vigas = [SimpleNamespace(beamIdent=SimpleNamespace(objectNumber=0, objectTitle=n),
                             NumNodes=lambda n=n: len(nos[n]), GetBeamNode=lambda k, n=n: nos[n][k]) for n in nos]
    feito = []
    f = SimpleNamespace(util=SimpleNamespace(DoIntersections=lambda: feito.append("inter")),
                        iterator=SimpleNamespace(GetNumObjects=lambda t: len(vigas), GetObject=lambda t, i: vigas[i]))
    m = mt.Montador(None, M, log=lambda *_: None)
    m._cruzamentos(f, "Tipo", [((500.0, 0.0), "VA", "VB"), ((1000.0, 0.0), "VA", "VC")])
    assert feito == ["inter"]
    assert nos["VA"][1].crossingType == 3 and nos["VB"][0].crossingType == 4
    assert nos["VA"][2].crossingType == 3            # nó indefinido da viga que recebe (V4 × V20 na 3ª rodada)
    assert nos["VA"][0].crossingType == 0 and nos["VB"][1].crossingType == 2       # outro nó fica como estava


def test_ida_leva_os_apoios_escolhidos_pelo_nome():
    from estructo.modelo.elementos import Viga
    e = edificio_exemplo()
    pav = next(p for p in e.pavimentos if p.vigas)
    v1 = pav.vigas[0]
    v2 = Viga("V9", b=0.15, h=0.40, pontos=[(2.5, -1.0), (2.5, 1.0)])
    v2.apoios = [v1.id]
    pav.vigas.append(v2)
    pl = next(p for p in ida.pacote(e)["plantas"] if p["nome"] == pav.nome)
    assert next(v for v in pl["vigas"] if v["nome"] == "V9")["apoios"] == [v1.nome]


# --- rodadas de validação (29/11/2026): tipos de análise e pilar poligonal ------------------------------------------

def test_montador_liga_o_vento_do_estructo_e_o_p_delta(tmp_path):
    """Com as ações horizontais ligadas no Estructo, o TQS recebe os mesmos casos de vento (V0, S1, rugosidade IV = 4,
    como no CARRPOR.DAT que o TQS grava,
    classe A = 0, S3 e o Ca de cada ângulo) e o P-Δ quando o critério é «sempre» (manual, TQSBuild.loads.windloads e
    model.secondOrderEfect). Sem vento: zero casos (D-658)."""
    log: list = []
    raiz = tmp_path / "TQS"
    raiz.mkdir()
    ed = _Gravador(log, "ed")
    B = SimpleNamespace(BuildingRoot=lambda: str(raiz), Building=lambda nomodelo="": ed, PORTICO_HORVER=3)
    m = mt.Montador(B, SimpleNamespace(), log=lambda s: None)
    analise = {"acoes_horizontais": True, "p_delta": "sempre",
               "vento": {"v0": 30.0, "s1": 1.0, "categoria": "IV", "classe": "A", "s3": 1.0, "excentricidade": 0.0,
                         "casos": [{"angulo": 90.0, "ca": 1.3, "cota_inicial": None},
                                   {"angulo": 0.0, "ca": 1.2, "cota_inicial": None}]}}
    m.edificio("EST-T", "MODELO", [("planta", "Fundação", 0.0, 1, 1, None)], analise)
    chamadas = [c for c in log if len(c) == 2]
    assert ("ed.loads.windloads.SetWindLoadParametersNBR", (30.0, 1.0, 4, 1.0, 0, 2)) in chamadas
    assert ("ed.loads.windloads.SetWindLoadCase", (0, 1.3, 90.0, 0, 0.0)) in chamadas
    assert ("ed.loads.windloads.SetWindLoadCase", (1, 1.2, 0.0, 0, 0.0)) in chamadas
    assert ("ed.model.secondOrderEfect", "=", 1) in log
    sem_ca = {**analise, "vento": {**analise["vento"], "casos": [{"angulo": 0.0, "ca": None}]}}
    with pytest.raises(RuntimeError, match="Ca"):
        mt.Montador(B, SimpleNamespace(), log=lambda s: None)._analise(ed, sem_ca)
    log.clear()
    mt.Montador(B, SimpleNamespace(), log=lambda s: None)._analise(ed, {"p_delta": "γz > 1,3"})
    assert ("ed.loads.windloads.SetWindLoadParametersNBR", (30.0, 1.0, 2, 1.0, 1, 0)) in [c for c in log if len(c) == 2]
    assert ("ed.model.secondOrderEfect", "=", 0) in log
    assert not any(c[0] == "ed.loads.outOfPlumbCases" for c in log)     # sem o critério, o desaprumo fica como está
    # D-368: ações horizontais desligadas = sem vento e sem desaprumo (zero casos de desaprumo no TQS)
    log.clear()
    mt.Montador(B, SimpleNamespace(), log=lambda s: None)._analise(ed, {"acoes_horizontais": False, "vento": None})
    assert ("ed.loads.windloads.SetWindLoadParametersNBR", (30.0, 1.0, 2, 1.0, 1, 0)) in [c for c in log if len(c) == 2]
    assert ("ed.loads.outOfPlumbCases", "=", 0) in log
    # D-367: com excentricidade, dois casos por ângulo no TQS, +e e −e
    log.clear()
    com_e = {**analise, "vento": {**analise["vento"], "excentricidade": 7.5}}
    mt.Montador(B, SimpleNamespace(), log=lambda s: None)._analise(ed, com_e)
    chamadas = [c for c in log if len(c) == 2]
    assert ("ed.loads.windloads.SetWindLoadParametersNBR", (30.0, 1.0, 4, 1.0, 0, 4)) in chamadas
    assert [c[1][:2] for c in chamadas if c[0] == "ed.loads.windloads.SetWindLoadCase"] == [(0, 1.3), (1, 1.3), (2, 1.2),
                                                                                             (3, 1.2)]
    assert [c[1][:5] for c in chamadas if c[0] == "ed.loads.windloads.AddWindEccentricity"] == [
        (0, -1, -1, -1, 7.5), (1, -1, -1, -1, -7.5), (2, -1, -1, -1, 7.5), (3, -1, -1, -1, -7.5)]


def test_pilar_poligonal_vai_com_os_vertices_relativos_ao_centro():
    """Pilar em L do Estructo sai como polígono no pacote (ida._pilar); a montagem lança COLUMNTYPE_P com os vértices
    menos o centro (inserção pelo centro). Oráculo à mão: L de 60 × 60 cm com abas de 20, cantos (0;0), (60;0),
    (60;20), (20;20), (20;60), (0;60); área 60·20 + 20·40 = 2000 cm²; centroide x = y = (1200·30 + 800·10)/2000 = 22."""
    dados = {"formato": "estructo-ida-tqs", "casos": [], "avisos": [],
             "plantas": [{"nome": "Fundação", "pe_direito": 0.0, "classe": 1, "repeticoes": 1, "vigas": [], "lajes": []},
                         {"nome": "Piso 1", "pe_direito": 3.0, "classe": 2, "repeticoes": 1, "vigas": [], "lajes": []}],
             "pilares": [{"nome": "P1", "nasce": "Fundação", "morre": "Piso 1", "lances": [
                 {"planta": "Piso 1", "secao": "P", "centro": [22.0, 22.0],
                  "poligono": [[0, 0], [60, 0], [60, 20], [20, 20], [20, 60], [0, 60]]}]}]}
    ops, _ = mt.plano(dados)
    pil = next(op for op in ops if op[0] == "pilar")
    assert pil[5] == "P" and pil[15] == ((-22.0, -22.0), (38.0, -22.0), (38.0, -2.0), (-2.0, -2.0), (-2.0, 38.0),
                                         (-22.0, 38.0))
    log: list = []
    M = SimpleNamespace(Model=lambda: _Gravador(log, "mod"), COLUMNTYPE_P=4, COLUMNSTART_NASCEDIRT=0,
                        COLUMNUSE_COMPRESSAO=0, COLUMNUSE_TIRANTE=4)
    mt.Montador(None, M, log=lambda s: None).modelo([pil])
    assert ("mod.current.globalColumnData.columnData.columnGeometry.sectionType", "=", 4) in log
    pts = [c[1] for c in log if len(c) == 2 and c[0] == "mod.current.globalColumnData.columnData.columnPolygon.Enter"]
    # fechado com o 1º vértice repetido (TSTMODEL2.PY): sem isso o TQS descartava o último e o L virava pentágono
    assert pts == [(-22.0, -22.0), (38.0, -22.0), (38.0, -2.0), (-2.0, -2.0), (-2.0, 38.0), (-22.0, 38.0),
                   (-22.0, -22.0)]


def test_avisa_carga_de_laje_que_o_tqs_arredonda():
    """R1 (29/11/2026): pela soma das cargas verticais, o TQS usou 0,10 tf/m² na laje lançada com 1 kN/m² =
    0,101972 tf/m². 0,20 tf/m² (redondo) não gera aviso."""
    def dados(g):
        return {"formato": "estructo-ida-tqs", "casos": [{"nome": "G", "natureza": "Permanente"}], "avisos": [],
                "pilares": [], "plantas": [{"nome": "Tipo", "pe_direito": 3.0, "classe": 7, "repeticoes": 1,
                                            "vigas": [], "lajes": [{"nome": "L1", "ponto": [100, 100],
                                                                     "espessura": 12, "cargas": {"G": g}}]}]}
    _, avisos = mt.plano(dados(1.0 / 9.80665))
    assert avisos == ["Tipo, L1: carga G 0.1020 tf/m² vai arredondada para 0.10 no TQS (ele guarda duas casas); para "
                      "comparar, use valores redondos em tf/m²"]
    assert mt.plano(dados(0.20))[1] == []


def _laje_retangular(nome, h, livres, nervura=None):
    """Laje 400 × 100 cm (perímetro 1000 cm) com os bordos livres dados por índice: 0 e 2 são os lados de 400, 1 e 3
    os de 100."""
    c = [[0, 0], [400, 0], [400, 100], [0, 100]]
    lados = [(c[i], c[(i + 1) % 4]) for i in range(4)]
    return {"nome": nome, "ponto": [200, 50], "espessura": h, "contorno": c, "cargas": {},
            "bordos_livres": [list(lados[i]) for i in livres], **({"nervura": nervura} if nervura else {})}


def test_laje_em_balanco_abaixo_do_minimo_do_tqs():
    """D-1522 (OBRA-9): o FXEXTME para com a laje em balanço de 8 cm contra o mínimo de 10 cm do PARFOR.DAT. Oráculo à
    mão, perímetro 1000 cm: um lado de 400 livre = 40 % ≥ 30 % (balanço); um lado de 100 = 10 % (não); 400 + 100 + 100
    = 60 %. h = 10 cm não está abaixo do mínimo; nervurada fica fora (o TQS confere a mesa por outro critério)."""
    lajes = [_laje_retangular("L1", 8, [0]), _laje_retangular("L2", 8, [1]), _laje_retangular("L3", 10, [0, 1, 3]),
             _laje_retangular("L4", 7, [0, 1, 3]), _laje_retangular("L5", 8, [0], nervura={"capa": 5})]
    assert mt.lajes_em_balanco_finas(lajes) == [("L1", 8.0), ("L4", 7.0)]
    assert mt.lajes_em_balanco_finas(lajes, minimo=8.0) == [("L4", 7.0)]       # critério da obra de origem, 8 cm
    dados = {"formato": "estructo-ida-tqs", "casos": [{"nome": "G", "natureza": "Permanente"}], "avisos": [],
             "pilares": [], "plantas": [{"nome": "Superior", "pe_direito": 3.0, "classe": 7, "repeticoes": 1,
                                         "vigas": [], "lajes": [lajes[0]]}]}
    avisos = mt.plano(dados)[1]
    assert any(a.startswith("Superior, L1: laje em balanço com h = 8 cm, abaixo do mínimo de 10 cm") for a in avisos)


def test_balanco_min_grava_a_linha_do_parfor(tmp_path):
    """--balanco-min troca só o valor da linha do PARFOR.DAT, na mesma coluna e em cp1252 (como o TQS grava)."""
    original = ["         1          (1) uso de tabela de plotagem (0) nao",
                "    10.000          Espessura mínima de laje em balanço cm",
                "    30.000          % bordos livres p/considr laje em balanço"]
    (tmp_path / "PARFOR.DAT").write_bytes("\r\n".join(original).encode("cp1252") + b"\r\n")
    assert mt.gravar_balanco_min(tmp_path, 8.0)
    lido = (tmp_path / "PARFOR.DAT").read_bytes().decode("cp1252").split("\r\n")
    assert lido[:3] == [original[0], "     8.000          Espessura mínima de laje em balanço cm", original[2]]
    (tmp_path / "PARFOR.DAT").write_bytes(b"    30.000          outro\r\n")
    assert not mt.gravar_balanco_min(tmp_path, 8.0)


@pytest.mark.parametrize("dfs, libera", [(60.0, False), (61.0, True), (70.0, True)])
def test_fundacao_rebaixada_mais_de_60_liga_o_criterio_do_parfor(tmp_path, dfs, libera):
    """D-3030: medido no TQS V25 (EST-SA4-UM60 passa, UM61 e UM70 param; LIB, 70 com o critério em 1, passa). A linha é
    a do PARFOR.DAT de fábrica, onde o critério vem 0."""
    original = ["     1.000          Arredondamento de rebaixo de furo em vigas",
                "         0          (1) Libera rebaixo de 60 cm da funda"]
    (tmp_path / "PARFOR.DAT").write_bytes("\r\n".join(original).encode("cp1252") + b"\r\n")
    ops = [("fundacao_dfs", "Fundação", "S1", dfs, ("P1",))]
    linhas = mt.liberar_rebaixo_fundacao(tmp_path, ops)
    lido = (tmp_path / "PARFOR.DAT").read_bytes().decode("cp1252").split("\r\n")
    assert lido[0] == original[0]
    assert lido[1] == ("         1" if libera else "         0") + "          (1) Libera rebaixo de 60 cm da funda"
    assert bool(linhas) is libera and all("S1" in x for x in linhas)


def test_fundacao_rebaixada_sem_a_linha_no_parfor_avisa(tmp_path):
    (tmp_path / "PARFOR.DAT").write_bytes(b"     1.000          outro\r\n")
    assert mt.liberar_rebaixo_fundacao(tmp_path, [("fundacao_dfs", "F", "S1", 70.0, ())])[0].startswith("AVISO")


def test_lote_desenha_a_grelha_antes_de_extrair():
    """Rodada base de 29/11/2026: com gridDraw=0 o lote da V26 parava na extração da grelha (FGREEXT)."""
    assert mt.PROCESSAMENTO["gridDraw"] == 1 and mt.PROCESSAMENTO["gridExtr"] == 1


def test_lote_com_vigas_pela_grelha_desliga_a_transferencia_do_portico(tmp_path):
    """T.12b2: com --vigas-grelha o lote vai com frameBeamsTrnsf=0 (vigas só com os esforços da grelha)."""
    tarefas = []

    class Job:
        def EnterTask(self, t):
            tarefas.append(t)

        def Execute(self):
            pass

    E = SimpleNamespace(Job=Job, TaskFolder=lambda *a: ("pasta", a), TaskGlobalProc=lambda **k: k)
    E.TaskFolder.FOLDER_FRAMES = 0
    mt.processar(E, "EST-T", None, vigas_grelha=True)
    assert tarefas[-1]["frameBeamsTrnsf"] == 0 and tarefas[-1]["gridDraw"] == 1
    assert tarefas[-1]["gridBeamsTrnsf"] == 1                       # sem ela as vigas ficam sem esforço (29/11/2026)
    tarefas.clear()
    mt.processar(E, "EST-T")
    assert tarefas[-1]["frameBeamsTrnsf"] == 1


def test_nervurada_furo_e_capitel_vao_ao_tqs():
    """Parte 2 do edifício de teste (29/11/2026): laje nervurada com fôrmas, furo e capitel.
    Oráculo à mão (NERV do TQS, inverso de importar_ldf._nervura, D-99): fôrma bidirecional com intereixo 60 cm,
    vazio embaixo 48 e em cima 53 → nervura embaixo LN = 60 − 48 = 12, em cima LS = 60 − 53 = 7, vazio médio
    DN = 60 − (12 + 7)/2 = 50,5 cm nas duas direções; capa 5 + altura 25 = 30 cm de altura total (capitel maciço)."""
    from estructo.modelo import Edificio, Pavimento
    from estructo.modelo.elementos import Laje, NervuraLaje, VazioLaje
    from estructo.modelo.formas_nervura import FormaNervura
    from estructo.tqs import ida
    forma = FormaNervura("T60", "teste", "bidirecional", 0.25, 0.60, 0.48, 0.53, 0.60, 0.48, 0.53)
    laje = Laje("L1", tipo="Nervurada", contorno=[(0, 0), (6, 0), (6, 6), (0, 6)], espessura=0.30,
                furos=[[(2.0, 2.0), (2.5, 2.0), (2.5, 2.5), (2.0, 2.5)]])
    laje.nervura = NervuraLaje(forma, 0.05, 0.0, 0.0, [VazioLaje((1.5, 1.5)), VazioLaje((3.3, 1.5), 0.30, 0.0)],
                               [[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]])
    fund, tipo = Pavimento("Fundação", 0.0, 0.0, "Fundação"), Pavimento("Tipo", 3.0, 3.0, "Tipo")
    tipo.lajes.append(laje)
    pac = json.loads(json.dumps(ida.pacote(Edificio("N", pavimentos=[fund, tipo]))))
    n = pac["plantas"][1]["lajes"][0]["nervura"]
    assert n["x"] == pytest.approx([12.0, 50.5, 7.0]) and n["y"] == pytest.approx([12.0, 50.5, 7.0])
    assert (n["capa"], n["altura"]) == (5.0, 25.0)
    assert [(v["centro"], v["dx"], v["dy"]) for v in n["vazios"]] == [([150.0, 150.0], 50.5, 50.5),
                                                                      ([330.0, 150.0], 30.0, 50.5)]
    assert not any("sai como maciça" in a for a in pac["avisos"])
    ops, _ = mt.plano(pac)
    assert ("furo", "Tipo", "L1", ((200.0, 200.0), (250.0, 200.0), (250.0, 250.0), (200.0, 250.0))) in ops
    assert ("capitel", "Tipo", "L1", ((0.0, 0.0), (100.0, 0.0), (100.0, 100.0), (0.0, 100.0)), 30.0) in ops
    log: list = []
    M = SimpleNamespace(Model=lambda: _Gravador(log, "mod"), Polygon=lambda mod: _Gravador(log, "pol"),
                        SLABTYPE_MACICA=0, SLABTYPE_NERVUR=1, TPLOAD_CARLAJ=1)
    mt.Montador(None, M, log=lambda s: None).modelo([op for op in ops if op[0] in ("laje", "furo", "capitel")])
    assert ("mod.floors.GetFloor.current.floorSlabData.slabGeometry.type", "=", 1) in log
    # D-992: fôrma do catálogo do edifício logo depois do tipo (sem ela o TQS zera HN e LS), medidas por cima
    i_tipo = log.index(("mod.floors.GetFloor.current.floorSlabData.slabGeometry.type", "=", 1))
    i_cat = log.index(("mod.floors.GetFloor.current.floorSlabData.slabGeometry.LoadManufacturer",
                       mt.FORMA_CATALOGO_TQS))
    i_hn = log.index(("mod.floors.GetFloor.current.floorSlabData.slabGeometry.ribHeight", "=", 25.0))
    assert i_tipo < i_cat < i_hn
    assert ("mod.floors.GetFloor.current.floorSlabData.slabGeometry.averageSizeX", "=", 50.5) in log
    moldes = [c[1] for c in log if len(c) == 2 and c[0].endswith("create.CreateSlabMould")]
    assert [m[1:] for m in moldes] == [(150.0, 150.0), (330.0, 150.0)]
    assert ("mod.floors.GetFloor.current.floorSlabData.slabMouldXSize", "=", 30.0) in log
    assert any(c[0].endswith("create.CreateSlabOpening") and c[1][1:] == (0, 0) for c in log if len(c) == 2)
    assert ("mod.floors.GetFloor.current.floorSlabData.dropPanelThickness", "=", 30.0) in log
    assert [c[1] for c in log if len(c) == 2 and c[0] == "pol.Enter"][:5] == [(200.0, 200.0), (250.0, 200.0),
                                                                             (250.0, 250.0), (200.0, 250.0),
                                                                             (200.0, 200.0)]


def test_nervurada_unidirecional_leva_o_tamanho_na_propria_forma():
    """VI.11e3e: nervuras numa direção só. Oráculo à mão: fôrma de intereixo 60, vazio 48 embaixo e em cima, bloco de
    60 cm de comprimento → NERV do TQS com X zerado e Y = LN 60 − 48 = 12, DN 60 − (12 + 12)/2 = 48, LS 12; peça inteira
    60 × 48 cm e a cortada em 35 cm fica 35 × 48. O tamanho vai em cada fôrma, porque o TQS toma o DN da laje (zero)."""
    from estructo.modelo import Edificio, Pavimento
    from estructo.modelo.elementos import Laje, NervuraLaje, VazioLaje
    from estructo.modelo.formas_nervura import FormaNervura
    from estructo.tqs import ida
    forma = FormaNervura("U60", "teste", "unidirecional", 0.25, 0.60, 0.48, 0.48, comprimento=0.60)
    laje = Laje("L1", tipo="Nervurada", contorno=[(0, 0), (6, 0), (6, 6), (0, 6)], espessura=0.30)
    laje.nervura = NervuraLaje(forma, 0.05, 0.0, 0.0, [VazioLaje((1.5, 1.5)), VazioLaje((2.1, 1.5), 0.35, 0.0)])
    fund, tipo = Pavimento("Fundação", 0.0, 0.0, "Fundação"), Pavimento("Tipo", 3.0, 3.0, "Tipo")
    tipo.lajes.append(laje)
    pac = json.loads(json.dumps(ida.pacote(Edificio("N", pavimentos=[fund, tipo]))))
    n = pac["plantas"][1]["lajes"][0]["nervura"]
    assert n["x"] == [0.0, 0.0, 0.0] and n["y"] == pytest.approx([12.0, 48.0, 12.0])
    assert [(v["dx"], v["dy"]) for v in n["vazios"]] == [(60.0, 48.0), (35.0, 48.0)]
    ops, _ = mt.plano(pac)
    log: list = []
    M = SimpleNamespace(Model=lambda: _Gravador(log, "mod"), Polygon=lambda mod: _Gravador(log, "pol"),
                        SLABTYPE_MACICA=0, SLABTYPE_NERVUR=1, TPLOAD_CARLAJ=1)
    mt.Montador(None, M, log=lambda s: None).modelo([op for op in ops if op[0] == "laje"])
    tamanhos = {e: [c[2] for c in log if len(c) == 3 and c[0].endswith(f"CreateSlabMould.averageSize{e}")] for e in "XY"}
    assert tamanhos == {"X": [60.0, 35.0], "Y": [48.0, 48.0]}
    # rodada EST-OP-LAJES-UNI: fôrma unidirecional do catálogo de fábrica e os campos X e Y da API trocados no LDF
    geo = "mod.floors.GetFloor.current.floorSlabData.slabGeometry"
    assert (f"{geo}.LoadManufacturer", ("Atex", "Atex 800U Capa 5.0 H 25.0")) in log
    assert (f"{geo}.averageSizeX", "=", 48.0) in log and (f"{geo}.averageSizeY", "=", 0.0) in log


def test_vazio_da_forma_girada_de_90_graus_nao_invade_a_viga():
    """VI.11e3e. Oráculo à mão: peça de 60 (ao longo da nervura) × 48 na fôrma a 90° ocupa 48 em x. Viga em x = 5,00 de b 15:
    face em 4,925. Centro em 4,635: 4,635 + 0,24 = 4,875 < 4,925, fica (sem o giro, 4,935, saía). Centro em 4,70:
    4,94 > 4,925, sai."""
    from estructo.modelo import Edificio, Pavimento
    from estructo.modelo.elementos import Laje, NervuraLaje, VazioLaje, Viga
    from estructo.modelo.formas_nervura import FormaNervura
    from estructo.tqs import ida
    forma = FormaNervura("U60", "teste", "unidirecional", 0.25, 0.60, 0.48, 0.48, comprimento=0.60)
    laje = Laje("L1", tipo="Nervurada", contorno=[(0, 0), (5, 0), (5, 5), (0, 5)], espessura=0.30)
    laje.nervura = NervuraLaje(forma, 0.05, 90.0, 0.0, [VazioLaje((4.635, 1.0)), VazioLaje((4.70, 3.0))])
    fund, tipo = Pavimento("Fundação", 0.0, 0.0, "Fundação"), Pavimento("Tipo", 3.0, 3.0, "Tipo")
    tipo.vigas.append(Viga("V1", b=0.15, h=0.50, pontos=[(5.0, 0.0), (5.0, 5.0)]))
    tipo.lajes.append(laje)
    pac = ida.pacote(Edificio("N", pavimentos=[fund, tipo]))
    assert [v["centro"] for v in pac["plantas"][1]["lajes"][0]["nervura"]["vazios"]] == [[463.5, 100.0]]
    assert sum("invade a viga V1" in a for a in pac["avisos"]) == 1


def test_vazio_que_toca_pilar_fica_fora_da_ida():
    """Rodada da parte 2 (29/11/2026): o TQS recusa fôrma sobre pilar («posição inválida», FXEXTME). Oráculo à mão:
    pilar 30 × 30 centrado em (20; 5) ocupa x de 19,85 a 20,15; vazio de 50,5 cm centrado em (19,60; 4,70) vai até
    x = 19,60 + 0,2525 = 19,8525 > 19,85 (invade 0,25 cm) e sai; o de (19,00; 4,70) vai até 19,2525 e fica."""
    from estructo.modelo import Edificio, Pavimento
    from estructo.modelo.elementos import Laje, NervuraLaje, Pilar, VazioLaje, sincronizar_lances
    from estructo.modelo.formas_nervura import FormaNervura
    from estructo.tqs import ida
    forma = FormaNervura("T60", "teste", "bidirecional", 0.25, 0.60, 0.48, 0.53, 0.60, 0.48, 0.53)
    fund, tipo = Pavimento("Fundação", 0.0, 0.0, "Fundação"), Pavimento("Tipo", 3.0, 3.0, "Tipo")
    e = Edificio("N", pavimentos=[fund, tipo])
    p = Pilar("P10", x=20.0, y=5.0, nasce_pavimento_id=fund.id, morre_pavimento_id=tipo.id)
    sincronizar_lances(e, p)
    for lc in p.lances:
        lc.b, lc.h = 0.30, 0.30
    e.pilares.append(p)
    laje = Laje("L1", tipo="Nervurada", contorno=[(0, 0), (20, 0), (20, 10), (0, 10)], espessura=0.30)
    laje.nervura = NervuraLaje(forma, 0.05, 0.0, 0.0, [VazioLaje((19.60, 4.70)), VazioLaje((19.00, 4.70))], [])
    tipo.lajes.append(laje)
    pac = ida.pacote(e)
    n = pac["plantas"][1]["lajes"][0]["nervura"]
    assert [v["centro"] for v in n["vazios"]] == [[1900.0, 470.0]]
    assert any("toca o pilar P10" in a for a in pac["avisos"])


def test_trelicada_vai_ao_tqs_com_enchimento_e_blocos():
    """S.5d (rodada de 30/11/2026, EST-CT-D4-P3-TREL, L1 do Piso 3): treliçada TR12 h 12, intereixo 42, bloco de 33,
    vigota a 0°, painel de 5 × 5 m com vigas 15 de borda e o P6 parede 20 × 200 centrado em (0; 5).
    Oráculo à mão: vão livre de 7,5 a 492,5 cm nas duas direções (485 cm). Nervura LNX = 42 − 33 = 9. Fileiras
    k = ⌊(485 − 9)/(33 + 9)⌋ = 11; sobra 485 − 11·33 − 10·9 = 32, borda 16 cm. Ao longo da vigota 485 = 4 × 120 + 5:
    4 peças por fileira (a de 5 cm sai), 44 blocos — o número que o TQS processou. O P6 ocupa x de −10 a 10 e y de
    400 a 600: as fileiras 10 (y 401,5–434,5) e 11 (443,5–476,5) têm a 1ª peça recortada de 7,5–127,5 para 10–127,5
    (117,5 cm, centro x 68,75) — os «2 de 118 × 33» do LDF do TQS."""
    from estructo.modelo import Edificio, Pavimento
    from estructo.modelo.elementos import Laje, NervuraLaje, Pilar, Viga, sincronizar_lances
    from estructo.modelo.formas_nervura import FormaNervura
    from estructo.tqs import ida
    fund, tipo = Pavimento("Fundação", 0.0, 0.0, "Fundação"), Pavimento("Piso 3", 3.0, 3.0, "Tipo")
    e = Edificio("N", pavimentos=[fund, tipo])
    p = Pilar("P6", x=0.0, y=5.0, nasce_pavimento_id=fund.id, morre_pavimento_id=tipo.id)
    sincronizar_lances(e, p)
    for lc in p.lances:
        lc.b, lc.h = 0.20, 2.00
    e.pilares.append(p)
    for nome, a, b in (("V1", (0, 0), (5, 0)), ("V2", (0, 5), (5, 5)), ("V3", (0, 0), (0, 5)), ("V4", (5, 0), (5, 5))):
        tipo.vigas.append(Viga(nome, b=0.15, h=0.50, pontos=[a, b]))
    forma = FormaNervura("TR12 h 12 i 42", "teste", "unidirecional", 0.12, 0.42, 0.30, 0.33)
    laje = Laje("L1", tipo="Treliçada", contorno=[(0, 0), (5, 0), (5, 5), (0, 5)], espessura=0.16)
    laje.nervura = NervuraLaje(forma, 0.04, 0.0, 0.0)
    tipo.lajes.append(laje)
    pac = json.loads(json.dumps(ida.pacote(e)))
    n = pac["plantas"][1]["lajes"][0]["nervura"]
    assert n["trelicada"] and n["catalogo_tqs"] == ["EPS LEV Unidirecional", "H12/33/120"]
    assert n["x"] == pytest.approx([9.0, 33.0, 0.0]) and n["y"] == [0.0, 0.0, 0.0]
    assert (n["capa"], n["altura"], n["intereixo"], n["angulo"]) == (4.0, 12.0, 42.0, 0.0)
    assert len(n["vazios"]) == 44
    assert sorted({v["centro"][1] for v in n["vazios"]})[:2] == pytest.approx([40.0, 82.0])
    cortados = [v for v in n["vazios"] if v["dx"] != 120.0]
    assert [(v["centro"], v["dx"], v["dy"]) for v in cortados] == [([68.75, 418.0], 117.5, 33.0),
                                                                   ([68.75, 460.0], 117.5, 33.0)]
    assert not any("sai como maciça" in a for a in pac["avisos"])
    ops, _ = mt.plano(pac)
    log: list = []
    M = SimpleNamespace(Model=lambda: _Gravador(log, "mod"), Polygon=lambda mod: _Gravador(log, "pol"),
                        SLABTYPE_MACICA=0, SLABTYPE_NERVUR=1, SLABTYPE_TRELIC=2, TPLOAD_CARLAJ=1)
    mt.Montador(None, M, log=lambda s: None).modelo([op for op in ops if op[0] == "laje"])
    geo = "mod.floors.GetFloor.current.floorSlabData.slabGeometry"
    assert (f"{geo}.type", "=", 2) in log
    assert (f"{geo}.mouldManufacturer", "=", "EPS LEV Unidirecional") in log
    assert not any(c[0].endswith("LoadManufacturer") for c in log)          # só procura no FABNER (nervuradas)
    assert (f"{geo}.bottomSpacingX", "=", 9.0) in log and (f"{geo}.averageSizeY", "=", 0.0) in log
    assert (f"{geo}.latticeJoistWidth", "=", 13.0) in log
    moldes = [c for c in log if len(c) == 2 and c[0].endswith("create.CreateSlabMould")]
    assert len(moldes) == 44
    tamanhos = [c[2] for c in log if len(c) == 3 and c[0].endswith("CreateSlabMould.averageSizeX")]
    assert sorted(tamanhos)[:2] == [117.5, 117.5] and len(tamanhos) == 44
    assert not any(c[0].endswith("DistributeSlabMould") for c in log)


def test_trelicada_sem_enchimento_conferido_sai_como_macica():
    from estructo.modelo import Edificio, Pavimento
    from estructo.modelo.elementos import Laje, NervuraLaje
    from estructo.modelo.formas_nervura import FormaNervura
    from estructo.tqs import ida
    fund, tipo = Pavimento("Fundação", 0.0, 0.0, "Fundação"), Pavimento("Tipo", 3.0, 3.0, "Tipo")
    laje = Laje("L1", tipo="Treliçada", contorno=[(0, 0), (4, 0), (4, 4), (0, 4)], espessura=0.20)
    laje.nervura = NervuraLaje(FormaNervura("TR16", "teste", "unidirecional", 0.16, 0.50, 0.38, 0.40), 0.04, 0.0)
    tipo.lajes.append(laje)
    pac = ida.pacote(Edificio("N", pavimentos=[fund, tipo]))
    assert "nervura" not in pac["plantas"][1]["lajes"][0]
    assert any("sem enchimento conferido" in a for a in pac["avisos"])
    assert any("treliçada sai como maciça" in a for a in pac["avisos"])


def test_vazio_sobre_viga_fica_fora_e_forma_sem_par_vai_como_a_generica():
    """PB.8 (D-1178; rodada EST-PB8-M-VAZIOS: sem os vazios a L3 do edifício-modelo passou do FXEXTME). Oráculo à mão:
    viga V2 de b 15 no eixo y = 5,00 ocupa y de 4,925 a 5,075; vazio de 65 cm centrado em (2,00; 5,35) vai de
    y = 5,35 − 0,325 = 5,025 < 5,075 (invade 5 cm) e sai; o de (2,00; 5,45) começa em 5,125 e fica.
    Fôrma de capa 5 + nervura 20 = 25 cm sem par no catálogo: no TQS a genérica «Atex 800 Capa 5 H 25» (o
    LoadManufacturer fixa CAPA 5 e HN 25, rodada EST-PB8-MODELO2), 5 + 25 = 30 cm no pacote, com aviso."""
    from estructo.modelo import Edificio, Pavimento
    from estructo.modelo.elementos import Laje, NervuraLaje, VazioLaje, Viga
    from estructo.modelo.formas_nervura import FormaNervura
    from estructo.tqs import ida
    forma = FormaNervura("CUB", "teste", "bidirecional", 0.20, 0.80, 0.65, 0.65, 0.80, 0.65, 0.65)
    fund, tipo = Pavimento("Fundação", 0.0, 0.0, "Fundação"), Pavimento("Tipo", 3.0, 3.0, "Tipo")
    e = Edificio("N", pavimentos=[fund, tipo])
    tipo.vigas.append(Viga("V2", b=0.15, h=0.50, pontos=[(0.0, 5.0), (10.0, 5.0)]))
    laje = Laje("L3", tipo="Nervurada", contorno=[(0, 5), (10, 5), (10, 10), (0, 10)], espessura=0.25)
    laje.nervura = NervuraLaje(forma, 0.05, 0.0, 0.0, [VazioLaje((2.0, 5.35)), VazioLaje((2.0, 5.45))], [])
    tipo.lajes.append(laje)
    pac = ida.pacote(e)
    lj = pac["plantas"][1]["lajes"][0]
    assert [v["centro"] for v in lj["nervura"]["vazios"]] == [[200.0, 545.0]]
    assert any("invade a viga V2" in a for a in pac["avisos"])
    assert (lj["espessura"], lj["nervura"]["capa"], lj["nervura"]["altura"]) == (30.0, 5.0, 25.0)
    assert any("genérica «Atex 800 Capa 5 H 25»" in a and "5 + 20 = 25 cm" in a for a in pac["avisos"])


def test_encontro_fora_da_secao_do_pilar_vai_ao_tqs_mesmo_dentro_do_circulo():
    """PB.8 (obra real, rodada EST-PB8-OBRA-1B): VB termina num vértice interno da VA a 13 cm em x e 17,5 cm em y do
    centro de um pilar 19 × 40 a 270°. Oráculo à mão (cm, origem no centro do pilar): a 270° o b (19) fica no y e o h
    (40) no x: a seção vai de x −20 a 20 e y −9,5 a 9,5. O encontro em (−13; −17,5) fica 8 cm abaixo da face y = −9,5,
    fora da seção, mas dentro do círculo que a envolve (raio √(19² + 40²)/2 = 22,14 > √(13² + 17,5²) = 21,80).
    No LDF original do TQS o nó é «A»/«R» (VB apoia na VA); sem o cruzamento o nó ficou «B»/«N» e o FXEXTME parou."""
    va = {"nome": "VA", "pontos": [[-13.0, -682.5], [-13.0, -17.5], [-13.0, 0.0]], "b": 14.0, "h": 50.0, "apoios": []}
    vb = {"nome": "VB", "pontos": [[-301.0, -17.5], [-13.0, -17.5]], "b": 14.0, "h": 40.0, "apoios": ["VA"]}
    dados = {"pilares": [{"nome": "P3", "lances": [{"planta": "C", "secao": "R", "b": 19.0, "h": 40.0, "angulo": 270.0,
                                                    "centro": [0.0, 0.0]}]}]}
    pil = mt.pilares_da_planta(dados, "C")
    assert mt._no_pilar(-13.0, -17.5, pil) is False
    assert mt._no_pilar(-13.0, -5.0, pil) is True        # dentro da seção (x −20..20, y −9,5..9,5)
    assert mt.cruzamentos([va, vb], "C", [], pil) == [(-13.0, -17.5, "VA", "VB")]


def test_secao_poligonal_retangular_vai_como_r():
    """PB.8 (sonda EST-PB8-SONDA-POL-D): o TQS grava o polígono retangular como «R 14/30 ANG 90». Oráculo à mão:
    contorno (0; 0), (0,30; 0), (0,30; 0,14), (0; 0,14) → 1º lado 30 cm a 0°, 2º 14 cm, centro (15; 7) cm; o L não é
    retângulo; o losango de lados iguais sem ângulo reto também não."""
    from estructo.tqs import ida
    (c, b, h, ang) = ida._retangulo([(0, 0), (0.30, 0), (0.30, 0.14), (0, 0.14)])
    assert (round(c[0], 6), round(c[1], 6), round(b, 6), round(h, 6), ang) == (0.15, 0.07, 0.30, 0.14, 0.0)
    assert ida._retangulo([(0, 0), (0.3, 0), (0.3, 0.14), (0.16, 0.14), (0.16, 0.4), (0, 0.4)]) is None
    assert ida._retangulo([(0, 0), (1, 0), (1.5, 0.866), (0.5, 0.866)]) is None


def test_secao_poligonal_zera_o_angulo_herdado():
    """PB.8 (rodada EST-PB8-OBRA-1C): a seção criada por ColumnCreateSection copia a de baixo (R a 270°) e o L de cima
    saía girado de −90°; a geometria poligonal grava sectionAngle 0."""
    class G:
        pass

    class Pol:
        def __init__(self):
            self.pts = []

        def Clear(self):
            self.pts = []

        def Enter(self, x, y):
            self.pts.append((x, y))
    m = mt.Montador.__new__(mt.Montador)
    m.M = type("M", (), {"COLUMNTYPE_P": 9, "COLUMNTYPE_C": 2, "COLUMNTYPE_R": 1})
    g, pol = G(), Pol()
    g.sectionAngle = 270.0
    m._geometria(g, pol, "P", 0, 0, 0, ((1.0, 1.0), (-1.0, 1.0), (-1.0, -1.0)))
    assert g.sectionType == 9 and g.sectionAngle == 0.0 and pol.pts[0] == (1.0, 1.0)


def test_carga_no_pilar_que_nasce_em_viga_fica_no_estructo():
    """PB.8 (rodada EST-PB8-O6): carga concentrada no ponto de um pilar que nasce em viga na planta; o TQS a pendura
    no nó da viga («CON» na viga) e o FXEXTME para. Oráculo: PN 20 × 20 nasce em viga no Piso em (2; 0); a carga em
    (2; 0) fica fora com aviso; a de (1; 0), fora da seção (x de 1,9 a 2,1), vai."""
    from estructo.modelo import Edificio, Pavimento
    from estructo.modelo.elementos import CargaPontual, Pilar, Viga, sincronizar_lances
    from estructo.tqs import ida
    fund, piso, cob = (Pavimento("Fundação", 0.0, 0.0, "Fundação"), Pavimento("Piso", 3.0, 3.0, "Tipo"),
                       Pavimento("Cobertura", 6.0, 3.0, "Cobertura"))
    e = Edificio("N", pavimentos=[fund, piso, cob])
    piso.vigas.append(Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (4.0, 0.0)]))
    p = Pilar("PN", x=2.0, y=0.0, nasce_pavimento_id=piso.id, morre_pavimento_id=cob.id, nasce_em="Viga")
    sincronizar_lances(e, p)
    for lc in p.lances:
        lc.b, lc.h = 0.20, 0.20
    e.pilares.append(p)
    piso.cargas_pontuais += [CargaPontual("C1", pontos=[(2.0, 0.0)], permanente=[0.0, 0.0, 1.0, 0.0, 0.0]),
                             CargaPontual("C2", pontos=[(1.0, 0.0)], permanente=[0.0, 0.0, 1.0, 0.0, 0.0])]
    pac = ida.pacote(e)
    cargas = next(pl for pl in pac["plantas"] if pl["nome"] == "Piso")["cargas"]
    assert [c["nome"] for c in cargas] == ["C2"]
    assert any("carga C1: no pilar PN, que nasce em viga" in a for a in pac["avisos"])
