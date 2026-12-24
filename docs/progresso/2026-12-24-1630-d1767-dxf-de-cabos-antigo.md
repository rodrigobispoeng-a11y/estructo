## 24/12/2026 — D-1767: cabos das vigas protendidas pelo DWG quando o DXF é mais antigo

- `tqs/cabos_vigas.py`: o `PRO####E.DXF` mais velho que o DWG dá lugar ao DWG, com aviso.
- Achado na reimportação da OBRA-15 (conferência do #2185): Cobertura com 6 cabos por viga no DXF e 5 no DWG e na
  tabela atuais (VPROT304=VPROT305).
- Testes: `test_cabos_vigas_dxf_velho_d1767.py` (3 novos).
