"""D-2017 (VI.10d8k, OBRA-4 02-01_PAV-LAZER): o desnível de cada piso auxiliar (PAX n) vem do MODELPAVX.DAT da raiz
do edifício do TQS (XML do modelador). Na OBRA-4 o lazer tem PAX 1 a 0,45 m e PAX 2 a 1,555 m; sem o arquivo, a
importação deduzia a meia altura da planta de baixo (1,555 m) para os dois, e as vigas do PAX 1 (V109, V111, V138,
V916) desciam 1,1 m: o pilar delas a 3,01 m andava 1,9× o TQS no vento X. O .POR do TQS tem os nós delas a 2,56 m
(= 3,01 − 0,45). XML inventado no formato do arquivo real; oráculos à mão.
"""
import pytest

from estructo.tqs.edificio_pasta import importar, ler_pasta, ler_pisos_auxiliares, pisos_auxiliares_da_pasta

from test_tqs_edificio_pasta import pasta  # noqa: F401  (fixture: Fundacao 0 e Cobertura 3 m, VT1 e VT2 na Cobertura)

MODELPAVX = """<?xml version="1.0"?>
<CModelador xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
 <ArqModelPavX>
  <m_iversao>1</m_iversao>
  <m_numpav>3</m_numpav>
  <m_mapapavgre>
   <CModelPavDad>
    <m_nompav>Fundacao</m_nompav>
    <m_edifpaxlis>
     <m_numdfspiso>1</m_numdfspiso>
     <m_dfspiso>
      <CEdifPax>
       <m_dfspiso>0.00000000000000e+000</m_dfspiso>
       <m_idrevit>0</m_idrevit>
      </CEdifPax>
     </m_dfspiso>
    </m_edifpaxlis>
   </CModelPavDad>
   <CModelPavDad>
    <m_nompav>Cobertura</m_nompav>
    <m_edifpaxlis>
     <m_numdfspiso>3</m_numdfspiso>
     <m_dfspiso>
      <CEdifPax>
       <m_dfspiso>0.00000000000000e+000</m_dfspiso>
      </CEdifPax>
      <CEdifPax>
       <m_dfspiso>4.50000000000000e-001</m_dfspiso>
      </CEdifPax>
      <CEdifPax>
       <m_dfspiso>1.55500000000000e+000</m_dfspiso>
      </CEdifPax>
     </m_dfspiso>
    </m_edifpaxlis>
   </CModelPavDad>
  </m_mapapavgre>
 </ArqModelPavX>
</CModelador>
"""


def test_le_os_pisos_auxiliares_por_planta():
    # item 0 = o próprio piso; item k = PAX k (m, positivo para baixo); a planta só com o piso 0 fica de fora
    assert ler_pisos_auxiliares(MODELPAVX.encode("latin-1")) == {"COBERTURA": [0.0, 0.45, 1.555]}


def test_sem_arquivo_nada(tmp_path):
    assert pisos_auxiliares_da_pasta(tmp_path) == ({}, [])


def test_desnivel_do_pax_vem_do_modelpavx(pasta):  # noqa: F811
    ldf = pasta / "Cobertura" / "Cobertura.LDF"
    ldf.write_bytes(ldf.read_bytes().replace(b"  VT2 S1 20.0/50.0\n", b"  VT2 S1 20.0/50.0 PAX 1\n"))
    e, avisos = importar(ler_pasta(pasta), 30.0)
    cob = next(p for p in e.pavimentos if p.nome == "Cobertura")
    # sem o MODELPAVX.DAT: meia altura da planta de baixo (Fundacao, 3,00 m) = 1,50 m, com aviso (D-112)
    assert [(n.numero, n.desnivel) for n in cob.niveis_auxiliares] == [(1, pytest.approx(1.50))]
    assert any("PAX 1" in a and "meia altura" in a for a in avisos)
    (pasta / "MODELPAVX.DAT").write_bytes(MODELPAVX.encode("latin-1"))
    e, avisos = importar(ler_pasta(pasta), 30.0)
    cob = next(p for p in e.pavimentos if p.nome == "Cobertura")
    # com ele: 0,45 m, o do TQS, sem hipótese
    assert [(n.numero, n.desnivel) for n in cob.niveis_auxiliares] == [(1, pytest.approx(0.45))]
    assert not any("PAX 1" in a and "meia altura" in a for a in avisos)
