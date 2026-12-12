import type { ButtonHTMLAttributes } from 'react'

const styles = {
  primary: 'bg-ink px-5 text-white hover:bg-link',
  secondary: 'border border-line bg-sheet px-5 hover:border-ink',
  danger: 'bg-danger px-5 text-white hover:brightness-90',
  text: 'px-2 text-link underline underline-offset-4 hover:text-ink',
}

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: keyof typeof styles
}

export function buttonClass(variant: keyof typeof styles) {
  return `inline-flex min-h-11 items-center justify-center rounded-[3px] font-semibold whitespace-nowrap ${styles[variant]}`
}

export function Button({ variant = 'primary', type = 'button', className = '', ...props }: ButtonProps) {
  return (
    <button
      type={type}
      className={`${buttonClass(variant)} cursor-pointer disabled:cursor-default disabled:opacity-60 ${className}`}
      {...props}
    />
  )
}
