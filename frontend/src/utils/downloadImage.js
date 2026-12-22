/** Download the displayed image using a file name without relying on cross-origin download attributes. */
export async function downloadImage(imageUrl, filename) {
  const response = await fetch(imageUrl);
  if (!response.ok) throw new Error('Image download failed');
  const image = await response.blob();
  if (!image.type.startsWith('image/')) throw new Error('Invalid image response');
  const extension = ({ 'image/jpeg': 'jpg', 'image/png': 'png', 'image/webp': 'webp', 'image/gif': 'gif', 'image/avif': 'avif' })[image.type] || 'jpg';
  const objectUrl = URL.createObjectURL(image);
  const link = document.createElement('a');
  link.href = objectUrl;
  link.download = `${filename}.${extension}`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
}
