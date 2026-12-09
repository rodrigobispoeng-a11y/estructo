## 09/12/2026 — OBRA-3 R02: vigas protendidas do TQS marcadas na importação

- O DIMENSOES do LDF termina com «PROTENDIDA» nas vigas protendidas (V901 'VP101' e V902 'VP102' do Superior, V901
  'VP201' da Cobertura). A importação agora marca `protensao` («Viga protendida»; com «FAI», «Viga faixa
  protendida», D-1338 hipótese), o que liga a hachura amarela/laranja da planta de fôrmas (D-1337) e manda a viga ao
  processamento de protendidas.
- A entrega detalha as duas na folha 016 «VIGAS PROTENDIDAS» (passiva, elevação dos cabos com as ordenadas a cada
  100 cm, tabela de protensão CP190 RB 12,7, notas e detalhes de ancoragem). Fila: trazer os cabos e a tabela dos
  arquivos PRO0004E/PRO0004T do TQS e montar essa folha.
- Teste: test_importar_ldf::test_viga_protendida_do_tqs_marcada.
