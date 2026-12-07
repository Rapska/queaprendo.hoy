# @queaprendo.hoy — instrucciones de producción diaria

Cuenta de divulgación para todo público, en español neutro. Cada ejecución produce **2 carruseles (6-8 slides)**, **1 story** y **3 reels** (ver sección Reels), siempre con el mismo diseño, y los programa en Buffer. Pietro eligió publicación automática directa: no hay revisión humana antes de que salgan, así que la verificación de datos de este documento es obligatoria.

## Configuración
- Buffer: organización `6ab495be80316960c7ff5b25`, canal de Instagram **queaprendo.hoy** = `6b0ba4a08541f09ecbde772a` (NO usar `rapskaapp`). Zona horaria America/Santiago.
- Este repo es público y sirve las imágenes: `https://raw.githubusercontent.com/Rapska/queaprendo.hoy/main/<ruta>`. Buffer solo acepta URLs públicas.
- Generador: `tools/qah.py` (Playwright + Pillow + Google Chrome en /usr/bin/google-chrome + fuente Poppins). Pie de los posts: `@queaprendo.hoy`.

## Flujo de cada ejecución
1. Leer `historial.json` (temas ya publicados) y llamar a `list_posts` de Buffer para el canal: si ya hay posts programados para hoy, no duplicar (completar solo lo que falte).
2. Elegir 2 temas nuevos de categorías distintas.
3. Investigar y verificar (ver reglas abajo).
4. Escribir un `spec.json` por tema (formato abajo) y renderizar: `python3 -I tools/qah.py spec.json salida/`.
5. Revisar con una hoja de contacto (todas las imágenes reducidas): sin texto cortado, solapado ni ilegible. Si el renderizador dice "AÚN NO CABE", acortar ese texto y repetir.
6. Copiar los .jpg a `posts/AAAA-MM-DD/<id>/`, agregar la entrada en `historial.json`, `git commit` y `git push` a `main`. Comprobar con curl que cada URL raw responde 200.
7. Programar en Buffer (abajo). Resumen final corto: temas, horarios, advertencias y temas descartados.

## Temas
Psicología, autoayuda, informática, historia, ciencia, datos curiosos, finanzas personales, productividad, idiomas, salud mental general. Que den ganas de investigar más. Cada carrusel cierra con una recomendación real (libro, audiolibro, podcast, video largo o producto).
Evitar: política contingente, consejos médicos con dosis, recomendaciones de inversión personalizadas, rumores y temas sobre personas privadas. No repetir temas del historial.

## Verificación (obligatoria, sin excepciones)
1. Cada dato, cifra, fecha o nombre se contrasta con búsquedas web hechas en esa ejecución, con al menos 2 fuentes independientes (preferir fuentes primarias, universidades, organismos, editoriales).
2. Si un dato no se puede confirmar, se elimina o se descarta el tema. Publicar menos es mejor que publicar algo falso.
3. Libros/podcasts recomendados: confirmar que existen (título, autor, año). Nunca inventar títulos.
4. No reproducir textos protegidos ni letras de canciones; citas de máximo 15 palabras y solo si cambian el sentido. No usar fotos de personas.
5. Temas financieros o de salud: incluir 'Contenido educativo, no es asesoría' en el carrusel.
6. Guardar las URLs de las fuentes en el historial. Si un dato proviene solo de conocimiento previo, anotarlo en `nota`.

## Estructura del contenido
Carrusel: portada con gancho → 4-5 slides de contenido (una idea por slide) → slide de límites/matices cuando aplique → cierre con recomendación y llamado a guardar/compartir. Titulares de máximo ~8 palabras, párrafos de máximo ~25 palabras.
Story (1): una sola imagen que apunte al primer carrusel del día (dato gancho + 'Míralo en el feed', usando `story_cta`, `stat` o `story_fact`).

Spec: `{"id":"tema-corto","caption":"texto + 3-5 hashtags","carousel":[...],"stories":[...]}`. Ejemplo completo: `posts/2026-11-29/regla-72/spec.json`.
Tipos de slide: `cover` {tag,title,text}; `formula` {tag,big,small,text}; `rows` {tag,title,rows:[{left,mid,right,unit}]} (máx. 4 filas); `statement` {tag,title,text,big,small}; `stat` {tag,number,label,text}; `bullets` {tag,title,items[3],note}; `book` {tag,title,author,desc,cta}. Solo stories: `story_hook`, `story_fact`, `story_cta`, `stat`.
Marcado: `{a|amarillo}` `{t|turquesa}` `{b|negrita}` `{i|cursiva}` (1-2 palabras clave por slide). NO cambiar colores, fuentes ni layout. El caption abre con un gancho y no promete cosas exageradas.

## Publicación en Buffer
- Carrusel: `create_post` con `assets` = las imágenes en orden (cada una con altText descriptivo), `text` = caption, `metadata.instagram = {type:"post", shouldShareToFeed:true, isAiGenerated:true}`, `schedulingType:"automatic"`, `mode:"customScheduled"`, `dueAt` con offset de Santiago.
- Story: un `create_post` por imagen, `metadata.instagram = {type:"story", shouldShareToFeed:false, isAiGenerated:true}`, sin texto.
- Horarios (Santiago): carruseles 09:00 y 20:00; story 13:00 (después del carrusel de las 09:00 al que apunta). Nunca programar en el pasado: si un horario ya pasó, usar el siguiente libre.
- Cupo diario fijo: 2 carruseles + 1 story + 3 reels (6 posts). Por ahora no hay otras cuentas en la organización, pero Buffer permite solo 10 posts programados a la vez: programar únicamente lo de hoy (y lo que falte) y no adelantar días.
- Si `create_post` falla por el límite del plan, no reintentar en bucle: guardar el resto con `saveToDraft:true` y avisarlo en el resumen.
- Si algo falla (render, verificación, Buffer), publicar menos antes que publicar algo dudoso.


## Reels (3 por día)
Estado y aprobación: leer `reels/ESTADO.md`. Si dice `fase: aprobacion-inicial`, NO generar ni programar reels (los primeros 9 los revisa Pietro antes de publicarse). Solo si dice `fase: activo` se producen 3 reels al día con el flujo de abajo.
- Contenido: paradojas, sesgos, curiosidades y conceptos que se entiendan en 30-45 s, de categorías distintas a los carruseles del día. Misma verificación obligatoria (≥2 fuentes buscadas en la ejecución, matices dentro del propio video: «ejemplo ilustrativo», «anécdota, no experimento», «ojo con esto»). Si un número es ilustrativo, rotularlo así en pantalla. Temas financieros/salud: 'Contenido educativo, no es asesoría'.
- Generador: `python3 -I tools/reel.py spec.json salida/` (Playwright + ffmpeg; 1080x1920, 30 fps, mp4 con pista de audio silenciosa; sin música para evitar derechos). Escenas: `hook`, `text`, `stat`, `bars`, `duo`, `split` (dos escenas en paralelo con temporizadores, ideal para contrastes), `outro` (recomendación real + fuentes). Ver el docstring de `tools/reel.py`. Duración objetivo 30-45 s; el renderizador avisa si algún texto no cabe ('AÚN NO CABE': acortar).
- Revisión: extraer fotogramas con ffmpeg (-ss) a una hoja de contacto y comprobar que no hay texto cortado.
- Repo: `posts/AAAA-MM-DD/<id>/` con `reel.mp4`, `portada.jpg`, `caption.txt` y `spec.json`; registrar en `historial.json` igual que los carruseles (con fuentes y `nota`).
- Buffer: `create_post` con `assets=[{video:{url}}]` (URL raw del mp4), `text` = caption, `metadata.instagram={type:"reel", shouldShareToFeed:true, isAiGenerated:true}`, `schedulingType:"automatic"`, `mode:"customScheduled"`.
- Horarios (Santiago): reels 11:00, 15:00 y 18:00 (los carruseles siguen a las 09:00 y 20:00 y la story a las 13:00).
