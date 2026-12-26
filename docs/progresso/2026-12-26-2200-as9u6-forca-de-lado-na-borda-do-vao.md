## 26/12/2026 — AS.9u6: força horizontal no guarda-corpo e vento na parede da borda dos vãos

- A abertura no piso e a na cobertura ganham a altura do corrimão e a força horizontal nele; no piso, «O piso segura a peça» (D-4044).
- A força do guarda-corpo e o vento na parede acima da cobertura fletem de lado e torcem a peça da borda; as vizinhas recebem pelo pórtico.
- A ligação da cantoneira na cobertura entra com essa força e essa torção; no piso, a verificação diz a torção que a ligação tem de segurar.
- Perfil que não aguenta sai com o que fazer: a laje presa, tubo ou perfil mais pesado.

Testes: `tests/test_forca_na_borda_dos_vaos_as9u6.py`. Capturas: `tools/bench/capturar_as9u6.py`.

Pendências: a flecha de lado e o giro não são verificados; a força não vai às fundações.
