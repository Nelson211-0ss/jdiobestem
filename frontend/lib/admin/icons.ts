import {
  ArrowLeftRight,
  AtSign,
  BookOpen,
  Briefcase,
  Building2,
  CalendarRange,
  Circle,
  Contact,
  FileStack,
  FileText,
  FlaskConical,
  Folder,
  Globe,
  GraduationCap,
  HeartHandshake,
  Landmark,
  Layers,
  LayoutDashboard,
  LayoutGrid,
  LayoutTemplate,
  Mail,
  Megaphone,
  Newspaper,
  Receipt,
  Rocket,
  School,
  ScrollText,
  Settings2,
  ShieldCheck,
  TrendingUp,
  Trophy,
  UserSearch,
  Users,
  Wallet,
  type LucideIcon,
} from 'lucide-react';

/**
 * Every icon the navigation can draw, by the name the resource registry and
 * the sidebar use for it.
 *
 * Named one by one rather than `import * as Icons`, which pulled the whole
 * icon library (well over a thousand icons) into every admin page. A name
 * missing here falls back to a plain circle, so add it alongside the resource.
 */
export const NAV_ICONS: Record<string, LucideIcon> = {
  ArrowLeftRight,
  AtSign,
  BookOpen,
  Briefcase,
  Building2,
  CalendarRange,
  Circle,
  Contact,
  FileStack,
  FileText,
  FlaskConical,
  Folder,
  Globe,
  GraduationCap,
  HeartHandshake,
  Landmark,
  Layers,
  LayoutDashboard,
  LayoutGrid,
  LayoutTemplate,
  Mail,
  Megaphone,
  Newspaper,
  Receipt,
  Rocket,
  School,
  ScrollText,
  Settings2,
  ShieldCheck,
  TrendingUp,
  Trophy,
  UserSearch,
  Users,
  Wallet,
};

export function navIcon(name: string): LucideIcon {
  return NAV_ICONS[name] ?? Circle;
}
