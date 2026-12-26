## 22/11/2026 07h30 UTC — Cargas: reservatório circular com lista Fortlev (D-470)

O que mudou:
- `estructo/cargas/reservatorios.py`: lista dos 14 modelos Fortlev (100 a 15.000 L) e peso da água (γw = 10 kN/m³,
  NBR 6120 tab. 1); o catálogo D.2L de antes continua no mesmo módulo.
- `CargaReservatorio` no pavimento (arquivo, comandos mover/espelhar/girar/copiar, validação, desfazer), somatório,
  grelha e pórtico (base circular em 96 lados recortada em células, total exato).
- Janela «Reservatório» (modelo da lista ou dimensões digitadas, natureza, caso, peso e pressão na base), comando na
  ribbon de Cargas, desenho na planta e edição por duplo clique.

Testes: `tests/test_cargas_reservatorio.py` (catálogo e peso; balanço da grelha (10; 12,5; 20) e (5; 5; 5) à mão;
caso do usuário; arquivo; validação; comando, desenho, edição e desfazer) e `tests/test_cobertura_reservatorios.py`.

Capturas: `docs/capturas/cargas-reservatorio-planta.png`, `docs/capturas/cargas-reservatorio-janela.png`.
Pendências: D-470 em aberto (peso vazio, outras marcas, retangular). Próximo: fatia 4b (combinação excepcional).
