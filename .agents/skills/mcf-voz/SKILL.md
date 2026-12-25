---
name: mcf-voz
description: Úsala cuando un video de MinecraftFrames lleve narración, voz en off, grabación de la persona, voz sintética de prueba o subtítulos palabra por palabra, o cuando la voz no coincida con la imagen, "the scene does not say it" o "no recording".
---

# Narración y subtítulos

Cada escena con `v.scene(say="...")` dura lo que su frase, y sus palabras son tiempos: `at="explota"`. Funciona **antes** de tener audio, con tiempos estimados.

## Pasos

1. Escribe las frases en `say`. Los números, como se dicen: "mil novecientos". Una idea por escena.
2. Anima con palabras (`at="palabra"`, `"palabra+0.3"`, `"palabra#2"`), nunca con segundos copiados de `times`: se mueven al llegar la voz.
3. `python3 -m minecraftframes script <nombre>` imprime el texto. Dáselo a la persona para que lo grabe de corrido, con una pausa de un segundo entre escenas.
4. Guarda la grabación en `projects/<nombre>/audio/voice.mp3` (o wav, m4a, ogg) y ejecuta `voice <nombre>`. También vale un archivo por escena que habla: `audio/scene-01.wav`, `scene-02.wav`...
5. `times <nombre>` y `check <nombre>` otra vez: las escenas cambiaron de duración.

Si la persona no quiere grabar, `voice <nombre> --test` hace una voz sintética (necesita internet, `--voice es-MX-DaliaNeural` la cambia). Di que es sintética al entregar. No imites la voz de una persona real.

## Problemas frecuentes

| Síntoma | Arreglo |
| --- | --- |
| `the scene does not say it` | El error enseña lo que dice la escena: usa una de esas palabras |
| No se pueden emparejar las palabras | La grabación no dice lo mismo que `say`: corrige `say`, o da un archivo por escena |
| Aviso de escenas sin grabación | Normal antes de grabar. El video saldrá mudo en ellas: no lo entregues como final sin decirlo |
| Sin red para `--test` | Sigue con los tiempos estimados y pide la grabación |
| Tapa el título | Los subtítulos van abajo: título en y = 0.17 a 0.25. `captions=False` en `Video` los quita |
