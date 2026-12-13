import React from 'react';
import { GenderStyle } from '../lib/types';
import { getInitials } from '../lib/api';

interface AvatarProps {
  name: string;
  gender?: GenderStyle;
  size?: number;
  rounded?: string;
}

export const UserAvatar: React.FC<AvatarProps> = ({
  name,
  gender = 'Auto',
  size = 36,
  rounded = 'rounded-xl',
}) => {
  if (gender === 'Female') {
    return (
      <svg
        viewBox="0 0 36 36"
        width={size}
        height={size}
        className={`shrink-0 ${rounded}`}
      >
        <defs>
          <linearGradient id={`fg-${size}`} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#8B5CF6" />
            <stop offset="100%" stopColor="#EC4899" />
          </linearGradient>
        </defs>
        <rect width="36" height="36" rx="9" fill={`url(#fg-${size})`} />
        <path
          d="M10 17c0-5 3.6-9 8-9s8 4 8 9v6c0 1.2-1 2-2 2h-1.5v-5.5c0-3-2-5-4.5-5s-4.5 2-4.5 5V25H12c-1 0-2-.8-2-2v-6z"
          fill="#1E1B4B"
          opacity="0.88"
        />
        <circle cx="18" cy="15.5" r="5" fill="#FDE6D8" />
        <path d="M13.5 14c1.5-2.5 5-3 9-.5-.5-2.5-2.5-4-4.5-4s-4 1.5-4.5 4.5z" fill="#1E1B4B" />
        <path d="M8.5 34c1-5.2 4.8-8 9.5-8s8.5 2.8 9.5 8H8.5z" fill="#F8FAFC" opacity="0.92" />
      </svg>
    );
  }

  if (gender === 'Male') {
    return (
      <svg
        viewBox="0 0 36 36"
        width={size}
        height={size}
        className={`shrink-0 ${rounded}`}
      >
        <defs>
          <linearGradient id={`mg-${size}`} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#2563EB" />
            <stop offset="100%" stopColor="#4F46E5" />
          </linearGradient>
        </defs>
        <rect width="36" height="36" rx="9" fill={`url(#mg-${size})`} />
        <circle cx="18" cy="15" r="5.2" fill="#FDE6D8" />
        <path
          d="M12.6 13.6c.4-3.2 2.7-5.1 5.6-5.1 3.1 0 5.3 1.9 5.4 5-.8-1.4-2.5-2.1-5.3-2.1-2.5 0-4.3.7-5.7 2.2z"
          fill="#0F172A"
        />
        <path d="M8.5 34c1-5.4 4.8-8.2 9.5-8.2s8.5 2.8 9.5 8.2H8.5z" fill="#E2E8F0" opacity="0.95" />
        <path
          d="M15.2 26l2.8 3.2L20.8 26"
          fill="none"
          stroke="#3B82F6"
          strokeWidth="1.6"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
    );
  }

  return (
    <div
      style={{ width: size, height: size, fontSize: Math.max(11, Math.round(size * 0.35)) }}
      className={`shrink-0 flex items-center justify-center font-bold text-white bg-gradient-to-br from-blue-600 to-indigo-600 shadow-sm ${rounded}`}
    >
      {getInitials(name)}
    </div>
  );
};
