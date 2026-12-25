import { validFile } from './catalog'
import { bookMessages } from './book-api'

export const limits: Record<string, number> = {
  title: 255, author: 255, category: 255, language: 50, publisher: 255, isbn: 20,
}
export const maxima: Record<string, number> = {
  publication_year: 32767, edition_number: 2147483647, printing_number: 2147483647,
}

function digits(value: string) {
  return value.replace(/[۰-۹٠-٩]/g, digit => String(digit.charCodeAt(0) % 16))
}

export function prepareBook(form: HTMLFormElement) {
  const data = new FormData(form)
  const errors: Record<string, string> = {}
  for (const [name, raw] of Array.from(data.entries())) {
    const control = form.elements.namedItem(name)
    const value = typeof raw === 'string' ? raw.trim() : raw.name
    if (!value) {
      data.delete(name)
      if (control && 'required' in control && control.required) {
        errors[name] = name === 'file' ? 'فایل کتاب را انتخاب کنید.' : 'تکمیل این بخش الزامی است.'
      }
      continue
    }
    if (typeof raw !== 'string') continue
    const max = maxima[name]
    const text = max ? digits(value) : value
    data.set(name, text)
    if (max && (!/^\d+$/.test(text) || Number(text) < 1 || Number(text) > max)) {
      errors[name] = `عدد صحیح بین ۱ و ${max.toLocaleString('fa')} وارد کنید.`
    } else if (limits[name] && Array.from(text).length > limits[name]) {
      errors[name] = `حداکثر ${limits[name].toLocaleString('fa')} نویسه مجاز است.`
    } else if (name === 'keywords' && text.split(/[,،]/).some(tag => Array.from(tag.trim()).length > 100)) {
      errors[name] = 'هر کلیدواژه حداکثر ۱۰۰ نویسه است.'
    }
  }
  return { data, errors }
}

// Read ZIP directory entries without extracting the book or loading its chapters.
async function validEpub(file: File) {
  const tail = new DataView(await file.slice(-65557).arrayBuffer()) // ZIP footer + maximum comment
  let end = tail.byteLength - 22
  while (end >= 0 && tail.getUint32(end, true) !== 0x06054b50) end--
  if (end < 0) return false
  const start = tail.getUint32(end + 16, true)
  const size = tail.getUint32(end + 12, true)
  if (start + size !== file.size - tail.byteLength + end) return false
  const directory = new DataView(await file.slice(start, start + size).arrayBuffer())
  const decoder = new TextDecoder()
  let mime = false, container = false, packageFile = false
  for (let i = 0; i < size;) {
    if (directory.getUint32(i, true) !== 0x02014b50) return false
    const length = directory.getUint16(i + 28, true)
    const name = decoder.decode(new Uint8Array(directory.buffer, i + 46, length))
    if (name === 'mimetype') {
      const offset = directory.getUint32(i + 42, true)
      const header = new DataView(await file.slice(offset, offset + 30).arrayBuffer())
      const body = offset + 30 + header.getUint16(26, true) + header.getUint16(28, true)
      mime = directory.getUint16(i + 10, true) === 0 && directory.getUint32(i + 24, true) === 20 &&
        await file.slice(body, body + 20).text() === 'application/epub+zip'
    }
    if (name === 'META-INF/container.xml') container = true
    if (name.endsWith('.opf')) packageFile = true
    i += 46 + length + directory.getUint16(i + 30, true) + directory.getUint16(i + 32, true)
  }
  return mime && container && packageFile
}

export async function fileProblem(file: File, cover: boolean) {
  const problem = cover ? 'تصویر معتبر JPEG، PNG یا WebP انتخاب کنید.' : bookMessages.format
  try {
    if (cover) {
      const bytes = new Uint8Array(await file.slice(0, 12).arrayBuffer())
      const header = String.fromCharCode(...bytes)
      if (!header.startsWith('\xff\xd8\xff') && !header.startsWith('\x89PNG') &&
          !(header.startsWith('RIFF') && header.endsWith('WEBP'))) return problem
      const image = await createImageBitmap(file)
      image.close()
      return ''
    }
    if (!await validFile(file)) return problem
    const valid = /\.pdf$/i.test(file.name)
      ? (await file.slice(-1024).text()).includes('%%EOF')
      : await validEpub(file)
    return valid ? '' : problem
  } catch {
    return problem
  }
}
