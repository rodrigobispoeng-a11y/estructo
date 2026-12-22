## 11/12/2026 — IU.F30: salvar sem refazer o 3D da miniatura

- Achado no perfil do Salvar no OBRA-7: depois de gravar, a miniatura 3D do Início (`refazer_miniaturas` →
  `_desenhar_miniatura_pedida` → `imagem_3d`) montava uma `Cena3D` nova e refazia o recorte dos encontros do edifício
  inteiro na linha da tela (o recorte guardado era o da abertura; depois das edições a conta voltava inteira).
- `Cena3D.carregar_como(outra)`: a cena da miniatura copia `por_elemento` e `exibidos` da vista 3D aberta do mesmo
  edifício (as edições já aplicadas nela); sem vista aberta, a conta de antes.
- OBRA-7 (xvfb): salvar 23,4 → 6,2 s. O resto é a validação e a gravação (em segundo plano).
- Teste: `tests/test_miniaturas_modelo.py::test_3d_do_edificio_pela_vista_aberta_igual_e_sem_recortar` (mesma imagem,
  sem `recortar_encontros`; outro edifício faz a conta).
