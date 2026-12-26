## 26/12/2026 — AS.10b: escada helicoidal

- Macro «Escada helicoidal» (`estructo/modelo/macros_helicoidal.py`): poste central, degraus de chapa sobre nervuras, chegada, guarda-corpo e placa do pé (D-3714).
- Verificação (`estructo/aco/helicoidal.py`): pórtico espacial só dela, com a sobrecarga em todos os degraus e só nos de um lado, os 2,5 kN na ponta do degrau e a
  força no corrimão (D-3715 e D-3716). Relatório «Perfis de aço»: grupo «Escadas helicoidais».
- Fora do pórtico do edifício, com o peso e as forças do pé e da chegada em aviso (D-3717).
- Comando `metalica.escada_helicoidal` no grupo «Aço» e na vista de trabalho. Capturas: `tools/bench/capturar_as10b.py`.

Pendência: AS.10d (ligação da chegada e forças da escada nos dois pisos).

- Revisão independente, 1ª rodada: reprovado. Entraram a punção da parede do poste e do montante, a conta das duas nervuras juntas, a recusa do primeiro degrau
  encostado na placa do pé e a do degrau de cima no corrimão. O poste de partida passou a TC 141,30 × 6,30.
