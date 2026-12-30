"""Same prompt, same model, only the image size changes."""
from io import BytesIO
from PIL import Image
from lambda_function import ask
photo=Image.open('samples/vehicle-damage.png')
for width in (photo.width, 640):
    scaled=photo.resize((width,round(photo.height*width/photo.width)), Image.Resampling.LANCZOS)
    f=BytesIO()
    scaled.save(f,format='PNG')
    r=ask('Em português, indique frente ou traseira e descreva o dano visível em uma frase.',f.getvalue())
    print(scaled.size,len(f.getvalue()),'bytes',r['usage']['inputTokens'],'input tokens')
    print(r['text'])
