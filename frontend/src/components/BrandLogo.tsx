interface Props {
  className?: string;
  /** Eski API ile uyumluluk için duruyor; yeni logo görselinde slogan zaten var. */
  showTagline?: boolean;
}

export default function BrandLogo({ className = 'h-10' }: Props) {
  return (
    <img
      src="/behtech-logo-wide.png"
      alt="BehTech Sales Hub"
      className={`w-auto object-contain object-left ${className}`}
    />
  );
}
