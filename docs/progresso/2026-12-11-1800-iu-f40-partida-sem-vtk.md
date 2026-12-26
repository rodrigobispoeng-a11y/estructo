## 11/12/2026 — IU.F40: janela principal nasce sem importar o VTK (I10)

Item I10 da segunda rodada do diagnóstico de desempenho.

- A montagem da `JanelaPrincipal` importava `estructo_ui.vista3d.widget` (e com ele o `renderer_vtk` e o VTK) só para
  zerar `Vista3D.estilo_projeto`. Agora zera só se a vista 3D já foi importada; senão ela nasce com o estilo padrão.
  A linha de pré-carga (IU.F11) segue carregando o VTK em paralelo, e a janela não espera mais por ela.
- Nuvem (disco quente): criar a janela 0,53 → 0,37 s e o VTK fora; no notebook a vigia media 5–13 s de partida com o
  VTK (conferir na próxima varredura da vigia).
- Teste: `tests/test_partida_sem_vtk_i10.py` (processo novo sem VTK; estilo zerado com a vista importada).
- Fica de fora o ezdxf (0,14 s na nuvem): vem por três módulos da protensão importados na partida; pede refatoração.
