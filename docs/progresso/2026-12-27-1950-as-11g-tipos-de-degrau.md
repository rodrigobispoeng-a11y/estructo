## 27/12/2026 — AS.11g: tipos de degrau do catálogo do Advance Steel

- Macros das escadas reta, em L e em U: pisos «Perfil U dobrado», «Chapa dobrada em Z» e «Bandeja com concreto», presos por solda, chapa lateral ou cantoneiras; «Superfície» lisa ou xadrez em todo piso de
  chapa, também na longarina central.
- Verificação do degrau, da ligação, da contenção lateral e da força no corrimão com cada um; o concreto da bandeja pesa nas longarinas e aparece no 3D e no IFC.
- Dúvidas D-4440 a D-4443, com os tipos do catálogo que ficaram de fora. Teste: `tests/test_tipos_de_degrau_as11g.py`. Capturas: `tools/bench/capturar_as11g.py`.
- Pendência, anterior a esta: com «Último degrau no nível do piso» e chapa lateral, um furo cai a 7 mm da borda, na emenda da longarina que chega em nível (qualquer piso); a conferência do modelo acusa.
