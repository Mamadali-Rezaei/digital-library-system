import { getAlpha2Codes } from 'i18n-iso-countries'
import { getCountries, getCountryCallingCode, type CountryCode } from 'libphonenumber-js'
import { ChevronDown, Phone } from 'lucide-react'

interface CountryPhoneFieldProps {
  country: string
  number: string
  countryError?: string
  numberError?: string
  onCountryChange(value: string): void
  onNumberChange(value: string): void
}

const regionNames = new Intl.DisplayNames(['fa'], { type: 'region' })
const isoCountryCodes = new Set(Object.keys(getAlpha2Codes()))
const countryOptions = getCountries()
  .filter((country) => isoCountryCodes.has(country))
  .map((country) => ({
    code: country,
    name: regionNames.of(country) ?? country,
    callingCode: getCountryCallingCode(country),
  }))
  .sort((first, second) => first.name.localeCompare(second.name, 'fa'))

function flagEmoji(country: CountryCode): string {
  return [...country].map((letter) => String.fromCodePoint(letter.charCodeAt(0) + 127397)).join('')
}

export function CountryPhoneField({
  country,
  number,
  countryError,
  numberError,
  onCountryChange,
  onNumberChange,
}: CountryPhoneFieldProps) {
  return (
    <div className="phone-fields" dir="ltr">
      <div className="form-field phone-country-field" dir="rtl">
        <label htmlFor="phone_country">کشور و پیش‌شماره</label>
        <div className="select-field">
          <select
            id="phone_country"
            name="phone_country"
            value={country}
            onChange={(event) => onCountryChange(event.target.value)}
            autoComplete="tel-country-code"
            aria-invalid={Boolean(countryError)}
            aria-describedby={countryError ? 'phone_country-error' : undefined}
          >
            {countryOptions.map(({ code, name, callingCode }) => (
              <option key={code} value={code}>
                {flagEmoji(code)} {name} (+{callingCode})
              </option>
            ))}
          </select>
          <ChevronDown size={16} aria-hidden="true" />
        </div>
        {countryError && <p className="field-error" id="phone_country-error">{countryError}</p>}
      </div>

      <div className="form-field phone-number-field" dir="rtl">
        <label htmlFor="phone_number">شماره تلفن (اختیاری)</label>
        <div className="input-with-icon phone-number-control">
          <Phone size={17} aria-hidden="true" />
          <input
            id="phone_number"
            name="phone_number"
            type="tel"
            inputMode="tel"
            dir="ltr"
            value={number}
            onChange={(event) => onNumberChange(event.target.value)}
            autoComplete="tel-national"
            aria-invalid={Boolean(numberError)}
            aria-describedby={numberError ? 'phone_number-error' : undefined}
          />
        </div>
        {numberError && <p className="field-error" id="phone_number-error">{numberError}</p>}
      </div>
    </div>
  )
}
