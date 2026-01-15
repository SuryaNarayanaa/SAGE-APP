import * as React from "react"

export const SageLogo = ({ className, ...props }: React.SVGProps<SVGSVGElement>) => (
  <svg 
    viewBox="0 0 32 32" 
    fill="none" 
    xmlns="http://www.w3.org/2000/svg" 
    className={className} 
    {...props}
  >
    <path 
      d="M16 2L4 9L16 16L28 9L16 2Z" 
      className="fill-primary/20 stroke-primary" 
      strokeWidth="2" 
      strokeLinecap="round" 
      strokeLinejoin="round"
    />
    <path 
      d="M4 23L16 30L28 23" 
      className="stroke-primary" 
      strokeWidth="2" 
      strokeLinecap="round" 
      strokeLinejoin="round"
    />
    <path 
      d="M4 9V23" 
      className="stroke-primary" 
      strokeWidth="2" 
      strokeLinecap="round" 
      strokeLinejoin="round"
    />
    <path 
      d="M28 9V23" 
      className="stroke-primary" 
      strokeWidth="2" 
      strokeLinecap="round" 
      strokeLinejoin="round"
    />
    <path 
      d="M16 16V30" 
      className="stroke-primary" 
      strokeWidth="2" 
      strokeLinecap="round" 
      strokeLinejoin="round"
    />
    <circle cx="16" cy="9" r="2" className="fill-primary" />
    <circle cx="16" cy="23" r="2" className="fill-primary" />
    <circle cx="22" cy="12.5" r="1.5" className="fill-primary/60" />
    <circle cx="10" cy="12.5" r="1.5" className="fill-primary/60" />
  </svg>
)

export const SageWordmark = ({ className, ...props }: React.SVGProps<SVGSVGElement>) => (
  <svg 
    viewBox="0 0 100 24" 
    fill="none" 
    xmlns="http://www.w3.org/2000/svg" 
    className={className} 
    {...props}
  >
    {/* Minimalist text logo could go here, or just use the font */}
  </svg>
)

export const CustomBrain = ({ className, ...props }: React.SVGProps<SVGSVGElement>) => (
  <svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" className={className} {...props}>
    <path d="M9.5 2C9.5 2 9.5 4 12 4C14.5 4 14.5 2 14.5 2" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/>
    <path d="M12 14C12 14 10 14 9 12C8 10 9 8 12 8C15 8 16 10 15 12C14 14 12 14 12 14Z" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/>
    <path d="M12 22C17.5228 22 22 17.5228 22 12C22 10.5 21.5 9 20.8 7.8" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/>
    <path d="M2 12C2 17.5228 6.47715 22 12 22" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/>
    <path d="M3.2 7.8C2.5 9 2 10.5 2 12" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/>
    <path d="M12 14V22" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/>
    <circle cx="12" cy="11" r="1" fill="currentColor"/>
    <circle cx="8" cy="16" r="1" fill="currentColor"/>
    <circle cx="16" cy="16" r="1" fill="currentColor"/>
  </svg>
)
