/**
 * The resource registry.
 *
 * Every dashboard screen is generated from these definitions: the nav, the list
 * table, the filters, the form, and which fields are editable. One place to
 * change when a model changes, rather than fourteen sets of near-identical
 * pages that drift apart.
 *
 * `key` matches both the API route segment and the name used in the ABAC
 * policy, so a permission check is always about the same string the user sees
 * in the URL.
 */

export type FieldType =
  | 'text'
  | 'textarea'
  | 'email'
  | 'tel'
  | 'number'
  | 'date'
  | 'time'
  | 'select'
  | 'boolean'
  | 'upload'
  | 'uploads'
  | 'list'
  /** The entries a compound expense is made of; see ExpenseLines. */
  | 'expenseLines'
  | 'readonly';

export type Field = {
  name: string;
  /** Options come from the countries table rather than this file. */
  source?:
    | 'country'
    | 'currency'
    | 'countryId'
    | 'office'
    | 'document'
    | 'staff'
    | 'project'
    | 'scholarship'
    | 'student'
    | 'school'
    | 'term'
    | 'team'
    | 'expense'
    | 'period'
    | 'schoolClass'
    | 'mentor'
    | 'mentee'
    | 'cohort'
    | 'event'
    | 'attendee'
    | 'story';
  label: string;
  type?: FieldType;
  /** Options may carry extra keys — see `narrowBy`. */
  options?: ({ value: string; label: string } & Record<string, unknown>)[];
  /**
   * Show only the options that belong to another field's value.
   *
   * The option carries a key of this same name — an office's `country`, a
   * term's `scholarship` — and only those matching the form's current value
   * are offered. Without it a term select is every term in the Foundation,
   * which is a list nobody can find their student's term in.
   *
   * An empty value, or Global, narrows nothing.
   */
  narrowBy?: string;
  help?: string;
  /** upload fields only: which folder in object storage to put the file in. */
  folder?: string;
  /** list fields only: the shape of one row. */
  itemFields?: { name: string; label: string; type?: 'text' | 'textarea' }[];
  /** list fields only: wording for the add button. */
  addLabel?: string;
  /** Full width in the two-column form grid. */
  wide?: boolean;
  /** What a new record starts with, where the model's default is not blank. */
  default?: string | boolean;
  /** Only offered while another field holds this value, e.g. lines on a compound expense. */
  showWhen?: { field: string; value: string };
  required?: boolean;
  /**
   * Set once, when the record is created, and shown as text thereafter.
   *
   * For a value other things are keyed on: editing it does not rename
   * anything, it quietly points the record at something that is not there.
   */
  lockedAfterCreate?: boolean;
};

export type Column = {
  name: string;
  label: string;
  /** Render as a status pill rather than plain text. */
  badge?: boolean;
  /** Format as a date-time. */
  date?: boolean;
  /** Right-aligned, tabular figures. */
  numeric?: boolean;
  /**
   * Render the value as a small thumbnail. Images show as a picture, files
   * (a PDF newsletter, a handbook) as a labelled chip — the value is a URL and
   * not every record's artwork is an image.
   */
  thumb?: boolean;
  className?: string;
};

/**
 * Records belonging to this one, listed on its detail page.
 *
 * Described as data rather than fetched by each page: a bursary is not usefully
 * read without the terms it runs over and the money sent under it, and the same
 * is true of a school and its students, or a project and its awards. The list
 * is fetched through the related resource's own endpoint, so this person's role
 * and country scope apply to it exactly as they do to that resource's own page.
 */
export type Related = {
  /** The resource to list. */
  resource: string;
  /** Its query parameter that points back at this record. */
  by: string;
  /** Heading. Defaults to the related resource's label. */
  label?: string;
  /** Column names to show. Defaults to the first few of its own. */
  columns?: string[];
  /** Match on this field of the record rather than on its id — a bursary's
   *  student, to list the other bursaries that student has. */
  idFrom?: string;
  /** No "New" button, where adding one from here would make no sense. */
  noNew?: boolean;
  /** Further fixed filters, for a list that needs more than one to narrow. */
  extra?: Record<string, string>;
};

export type Resource = {
  key: string;
  label: string;
  singular: string;
  /**
   * More than one of them, where adding an "s" gets it wrong.
   *
   * "5 activity log" and "7 bursarys" were both printed, from two different
   * naive rules — one using the label, one adding a letter. Neither is a plural
   * of anything.
   */
  plural?: string;
  group: 'Inbox' | 'Giving' | 'Programmes' | 'Website' | 'Operations' | 'Access';
  /**
   * Nests this resource under a named, expandable sidebar row alongside its
   * siblings — the way Newsletters and Subscribers are two halves of one job.
   * It changes navigation only; routes and permissions are unaffected.
   *
   * A `/` nests one group inside another: `Website/Newsletter` puts the
   * newsletter pair inside the website group rather than beside it. Two levels
   * is the limit, which is as deep as a nav can go before nobody can find
   * anything in it.
   */
  parent?: string;
  icon: string;
  description?: string;
  columns: Column[];
  fields: Field[];
  filters?: Field[];
  /** What hangs off one record, shown beneath it. */
  related?: Related[];
  searchHint?: string;
  /** A record of what someone sent — creating one by hand makes no sense. */
  noCreate?: boolean;
  /**
   * Reachable, but not listed in the nav.
   *
   * For a resource that is always arrived at from somewhere else: a
   * colleague's access is read on their own record, and the history of a
   * record sits beside that record. A nav row for either is a second way to
   * something nobody looks for on its own — and every row costs the ones
   * around it.
   *
   * It hides the row and nothing else. The routes, the permissions and the
   * links into them are untouched, which is what makes it safe to use on the
   * access screen: it is still the only place access is granted.
   */
  unlisted?: boolean;
  /**
   * This record has no page of its own; its row leads somewhere else.
   *
   * A term is a row of dates and figures about one student — opening it showed
   * the same fields again with nothing around them, when what somebody clicking
   * a term wants is that student. `field` names the column on the row holding
   * the id to go to.
   *
   * The detail route refuses for a resource that declares this, so there is one
   * answer to "where does this go" rather than two.
   */
  detailsAt?: { resource: string; field: string };
  /**
   * Written by the application, never by a person. Its detail page is shown as
   * a record rather than as a form nobody may submit, and it offers no create.
   */
  readOnly?: boolean;
  /**
   * After saving, go to the record this one belongs to rather than to its own
   * list. `field` names the column holding that record's id.
   */
  returnTo?: { resource: string; field: string; tab?: string };
  /** Go to the new record after creating it, rather than back to the list. */
  openAfterCreate?: boolean;
  titleField?: string;
  /**
   * Show the website beside the form while a record is edited.
   *
   * Described with strings rather than a function: the resource is handed to a
   * client component, and a function cannot cross that boundary. The URL is
   * `basePath` followed by the record's `field`.
   */
  preview?: { basePath: string; field: string };
};

/**
 * Filled in at render time from the operating-countries table, so adding a
 * country is a row in the dashboard rather than an edit here. `DYNAMIC` marks
 * the fields that get substituted; see `withOptions` below.
 */
export const DYNAMIC = { country: 'country', currency: 'currency' } as const;

const COUNTRY_OPTIONS: { value: string; label: string }[] = [];
const CURRENCY_OPTIONS: { value: string; label: string }[] = [];

const SCHOOL_LEVEL_OPTIONS = [
  { value: 'primary', label: 'Primary' },
  { value: 'secondary', label: 'Secondary' },
  { value: 'combined', label: 'Combined (Primary & Secondary)' },
  { value: 'vocational', label: 'Vocational / Technical' },
  { value: 'tertiary', label: 'Tertiary' },
];

// Which regions each country has, matching School.REGIONS. Kenya's are the
// former provinces; its counties go in the district field.
const REGIONS_BY_COUNTRY: Record<string, [string, string][]> = {
  UG: [
    ['central', 'Central'],
    ['eastern', 'Eastern'],
    ['northern', 'Northern'],
    ['western', 'Western'],
  ],
  SS: [
    ['bahr_el_ghazal', 'Bahr el Ghazal'],
    ['equatoria', 'Equatoria'],
    ['upper_nile', 'Upper Nile'],
  ],
  KE: [
    ['central', 'Central'],
    ['coast', 'Coast'],
    ['eastern', 'Eastern'],
    ['nairobi', 'Nairobi'],
    ['north_eastern', 'North Eastern'],
    ['nyanza', 'Nyanza'],
    ['rift_valley', 'Rift Valley'],
    ['western', 'Western'],
  ],
};

/** For the form, which narrows them to the school's country. */
const SCHOOL_REGION_OPTIONS = Object.entries(REGIONS_BY_COUNTRY).flatMap(([country, regions]) =>
  regions.map(([value, label]) => ({ value, label, country }))
);

/** For the filter, where Uganda's Central and Kenya's are one entry. */
const SCHOOL_REGION_FILTER = SCHOOL_REGION_OPTIONS.filter(
  (option, index, all) => all.findIndex((o) => o.value === option.value) === index
).map(({ value, label }) => ({ value, label }));

/** What a bursary can be for. A school's levels, without "combined". */
const BURSARY_LEVEL_OPTIONS = [
  { value: 'primary', label: 'Primary' },
  { value: 'secondary', label: 'Secondary' },
  { value: 'vocational', label: 'Vocational / Technical' },
  { value: 'tertiary', label: 'University / Tertiary' },
];

// The job titles the Foundation uses. The value is the title itself, so a
// record keeps exactly the words it had and the website prints them unchanged.
const ROLE_OPTIONS = [
  'Founder & Executive Director',
  'Executive Director',
  'Country Director',
  'Programs Director',
  'Projects Manager',
  'Programs Coordinator',
  'Project Coordinator',
  'Finance Manager',
  'Accountant',
  'Administrator',
  'Communications Officer',
  'Fundraising Officer',
  'Monitoring & Evaluation Officer',
  'Field Officer',
  'IT Officer',
  'Senior Civil Engineer',
  'Trainer',
  'Mentor',
  'Volunteer',
  'Board Member',
  'Advisor',
  'Driver',
].map((title) => ({ value: title, label: title }));

const MENTOR_MODE_OPTIONS = [
  { value: 'in_person', label: 'In person' },
  { value: 'remote', label: 'Remote' },
  { value: 'both', label: 'Either' },
];

const EVENT_KIND_OPTIONS = [
  { value: 'mentorship', label: 'Mentorship session' },
  { value: 'science_fair', label: 'Science fair' },
  { value: 'workshop', label: 'Workshop or training' },
  { value: 'school_visit', label: 'School visit' },
  { value: 'outreach', label: 'Community outreach' },
  { value: 'meeting', label: 'Meeting' },
  { value: 'fundraiser', label: 'Fundraiser' },
  { value: 'other', label: 'Other' },
];

/** In order. The event page draws its progress from this, so the order matters. */
export const EVENT_STAGE_OPTIONS = [
  { value: 'idea', label: 'Idea' },
  { value: 'planning', label: 'Planning' },
  { value: 'confirmed', label: 'Confirmed' },
  { value: 'on_the_day', label: 'On the day' },
  { value: 'wrap_up', label: 'Wrap-up' },
  { value: 'closed', label: 'Closed' },
  { value: 'cancelled', label: 'Cancelled' },
];

/** Who somebody was at an event as. */
export const EVENT_ROLE_OPTIONS = [
  { value: 'student', label: 'Student' },
  { value: 'guardian', label: 'Parent or guardian' },
  { value: 'teacher', label: 'Teacher' },
  { value: 'mentor', label: 'Mentor' },
  { value: 'staff', label: 'Staff or volunteer' },
  { value: 'guest', label: 'Guest' },
  { value: 'media', label: 'Media' },
];

export const ATTENDANCE_OPTIONS = [
  { value: 'invited', label: 'Invited' },
  { value: 'confirmed', label: 'Coming' },
  { value: 'attended', label: 'Attended' },
  { value: 'absent', label: 'Did not come' },
];

export const SESSION_STATUS_OPTIONS = [
  { value: 'planned', label: 'Planned' },
  { value: 'done', label: 'Done' },
  { value: 'changed', label: 'Done, with changes' },
  { value: 'skipped', label: 'Did not happen' },
];

const TASK_PHASE_OPTIONS = [
  { value: 'before', label: 'Before' },
  { value: 'on_the_day', label: 'On the day' },
  { value: 'after', label: 'After' },
];

/** The five lines of the feedback form, in its order. */
export const FEEDBACK_RATINGS = [
  { name: 'overall', label: 'The session overall' },
  { name: 'topics', label: 'The topics covered' },
  { name: 'mentor_time', label: 'Time to talk with a mentor or mentee' },
  { name: 'clarity', label: 'How clearly things were explained' },
  { name: 'venue', label: 'The venue and organisation' },
];

export const FEEDBACK_ROLE_OPTIONS = [
  { value: 'mentor', label: 'Mentor' },
  { value: 'mentee', label: 'Mentee' },
  { value: 'teacher', label: 'Teacher' },
  { value: 'guardian', label: 'Parent or guardian' },
  { value: 'guest', label: 'Guest' },
];

export const COME_AGAIN_OPTIONS = [
  { value: 'yes', label: 'Yes' },
  { value: 'maybe', label: 'Maybe' },
  { value: 'no', label: 'No' },
];

export const MENTORING_OPTIONS = [
  { value: 'have', label: 'Have a mentor' },
  { value: 'be', label: 'Be a mentor' },
  { value: 'not_now', label: 'Not now' },
];

/** The nav group the events pages share. The sidebar adds the calendar to it. */
export const EVENTS_GROUP = 'Events & calendar';

const PAIRING_STATUS_OPTIONS = [
  { value: 'proposed', label: 'Proposed' },
  { value: 'active', label: 'Active' },
  { value: 'paused', label: 'Paused' },
  { value: 'completed', label: 'Completed' },
  { value: 'ended', label: 'Ended early' },
];

const EXPENSE_KIND_OPTIONS = [
  { value: 'simple', label: 'Simple: one amount' },
  { value: 'compound', label: 'Compound: made of several entries' },
];

const EXPENSE_CATEGORY_OPTIONS = [
  'Travel and transport',
  'Equipment and materials',
  'Venue and facilities',
  'Printing and stationery',
  'Refreshments',
  'Staff costs',
  'Utilities and communications',
  'Other',
].map((label) => ({ value: label, label }));

const EXPENSE_APPROVAL_OPTIONS = [
  { value: 'pending', label: 'Pending' },
  { value: 'approved', label: 'Approved' },
  { value: 'rejected', label: 'Rejected' },
  { value: 'paid', label: 'Paid' },
];

const PRIORITY_OPTIONS = [
  { value: 'low', label: 'Low' },
  { value: 'medium', label: 'Medium' },
  { value: 'high', label: 'High' },
  { value: 'urgent', label: 'Urgent' },
];

const GRANT_STAGE_OPTIONS = [
  { value: 'identified', label: 'Identified' },
  { value: 'eligibility', label: 'Checking eligibility' },
  { value: 'drafting', label: 'Drafting' },
  { value: 'submitted', label: 'Submitted' },
  { value: 'review', label: 'Under review' },
  { value: 'awarded', label: 'Awarded' },
  { value: 'declined', label: 'Declined' },
  { value: 'reporting', label: 'Reporting' },
  { value: 'closed', label: 'Closed' },
];

const INVOICE_STATUS_OPTIONS = [
  { value: 'received', label: 'Received' },
  { value: 'approved', label: 'Approved for payment' },
  { value: 'queried', label: 'Queried' },
  { value: 'cancelled', label: 'Cancelled' },
];

const SALARY_STATUS_OPTIONS = [
  { value: 'unpaid', label: 'Unpaid' },
  { value: 'part_paid', label: 'Part paid' },
  { value: 'paid', label: 'Paid' },
];

const DEPARTMENT_OPTIONS = [
  { value: 'executive', label: 'Executive' },
  { value: 'programmes', label: 'Programmes' },
  { value: 'finance', label: 'Finance' },
  { value: 'operations', label: 'Operations' },
  { value: 'fundraising', label: 'Fundraising' },
  { value: 'communications', label: 'Communications' },
  { value: 'people', label: 'People & HR' },
];

const EMPLOYMENT_TYPE_OPTIONS = [
  { value: 'full_time', label: 'Full time' },
  { value: 'part_time', label: 'Part time' },
  { value: 'contract', label: 'Contract' },
  { value: 'volunteer', label: 'Volunteer' },
  { value: 'intern', label: 'Intern' },
  { value: 'advisor', label: 'Advisor or board member' },
];

const STANDING_OPTIONS = [
  { value: 'onboarding', label: 'Onboarding' },
  { value: 'active', label: 'Active' },
  { value: 'on_leave', label: 'On leave' },
  { value: 'left', label: 'Left' },
];

const SCHOOL_PAYMENT_METHOD_OPTIONS = [
  { value: 'bank', label: 'Bank transfer' },
  { value: 'school_pay', label: 'School Pay' },
  { value: 'paybill', label: 'M-Pesa Paybill' },
  { value: 'mobile_money', label: 'Mobile money' },
  { value: 'other', label: 'Other' },
];

const SCHOOL_STATUS_OPTIONS = [
  { value: 'active', label: 'Active' },
  { value: 'prospective', label: 'Prospective' },
  { value: 'dormant', label: 'Dormant' },
];

const TRIAGE_OPTIONS = [
  { value: 'new', label: 'New' },
  { value: 'in_review', label: 'In review' },
  { value: 'contacted', label: 'Contacted' },
  { value: 'closed', label: 'Closed' },
  { value: 'spam', label: 'Spam' },
];

const INTEREST_OPTIONS = [
  { value: 'mentorship', label: 'Mentorship' },
  { value: 'event', label: 'Event organization' },
  { value: 'tutoring', label: 'STEM tutoring' },
  { value: 'outreach', label: 'Community outreach' },
  { value: 'other', label: 'Other' },
];

const CATEGORY_OPTIONS = [
  // The nine categories in the Student Project Handbook 2026/27.
  { value: 'engineering_design', label: 'Engineering and Design' },
  { value: 'robotics', label: 'Robotics and Automation' },
  { value: 'computing_ai', label: 'Computer Science and Artificial Intelligence' },
  { value: 'physical', label: 'Physical Sciences' },
  { value: 'biological', label: 'Biological and Life Sciences' },
  { value: 'environment', label: 'Environmental Science and Climate' },
  { value: 'agriculture', label: 'Agriculture and Food Security' },
  { value: 'health', label: 'Health and Biomedical Innovation' },
  { value: 'mathematics', label: 'Mathematics and Data Science' },
  // The workbook's earlier six, kept so registrations made before the change still display.
  { value: 'life', label: 'Life & Environmental Sciences (earlier list)' },
  { value: 'engineering', label: 'Engineering & Technology (earlier list)' },
  { value: 'software', label: 'Computer Science & Software (earlier list)' },
  { value: 'innovation', label: 'Innovation & Entrepreneurship (earlier list)' },
  { value: 'community', label: 'Community & Social Impact (earlier list)' },
];

/** The eight stages published on /secondary-research, in order. */
const STAGE_OPTIONS = [
  { value: 'handbook_released', label: '1. Handbook released to schools' },
  { value: 'project_chosen', label: '2. Choose a project, find a mentor' },
  { value: 'proposal_submitted', label: '3. Submit your proposal' },
  { value: 'under_review', label: '4. Review and feedback' },
  { value: 'research_and_build', label: '5. Research and build' },
  { value: 'school_fair', label: '6. School-level fair' },
  { value: 'regional_fair', label: '7. Regional fair' },
  { value: 'national_fair', label: '8. National fair' },
];

const triageFields: Field[] = [
  { name: 'status', label: 'Status', type: 'select', options: TRIAGE_OPTIONS },
  { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
  { name: 'office', label: 'Office', type: 'select', options: [], source: 'office', narrowBy: 'country', help: 'Narrows to the chosen country.' },
  { name: 'staff_notes', label: 'Internal notes', type: 'textarea', wide: true, help: 'Never shown on the website.' },
];

export const RESOURCES: Resource[] = [
  {
    key: 'volunteers',
    label: 'Volunteers',
    parent: 'People & HR',
    singular: 'volunteer',
    group: 'Operations',
    icon: 'HeartHandshake',
    description:
      'Everyone who has offered their time, from the form they sent to the page that thanks them. One record rather than two: recognising somebody used to mean typing their name again on a different screen, and nothing tied the two together.',
    titleField: 'name',
    searchHint: 'name, email, phone, message',
    columns: [
      { name: 'photo', label: '', thumb: true },
      { name: 'name', label: 'Name' },
      { name: 'email', label: 'Email' },
      { name: 'interest_display', label: 'Interest' },
      { name: 'status_display', label: 'Status', badge: true },
      { name: 'is_published', label: 'Named publicly' },
    ],
    filters: [
      { name: 'status', label: 'Status', type: 'select', options: TRIAGE_OPTIONS },
      { name: 'interest', label: 'Interest', type: 'select', options: INTEREST_OPTIONS },
      {
        name: 'is_published', label: 'On the website', type: 'select',
        options: [
          { value: 'true', label: 'Named publicly' },
          { value: 'false', label: 'Not named' },
        ],
      },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
    ],
    fields: [
      // What the volunteer themselves said. Typed here only when somebody is
      // being added by hand; once the record exists it is what that person
      // sent, and the API stops accepting changes to it.
      { name: 'name', label: 'Name', type: 'text', required: true, wide: true, lockedAfterCreate: true },
      { name: 'email', label: 'Email', type: 'email', lockedAfterCreate: true },
      { name: 'phone', label: 'Phone', type: 'tel', lockedAfterCreate: true },
      {
        name: 'interest', label: 'Area of interest', type: 'select', options: INTEREST_OPTIONS,
        lockedAfterCreate: true,
      },
      {
        name: 'message', label: 'Why they want to volunteer', type: 'textarea', wide: true,
        lockedAfterCreate: true,
      },

      // Thanking them. Separate from the triage status below: closing an
      // application and naming somebody on the website are different
      // decisions, often taken months apart.
      { name: 'is_published', label: 'Name them on the volunteers page', type: 'boolean', wide: true },
      { name: 'role', label: 'What they did', type: 'text', wide: true, help: 'e.g. STEM tutoring, or Science fair judge.' },
      { name: 'bio', label: 'Why they are recognised', type: 'textarea', wide: true },
      { name: 'photo', label: 'Photograph', type: 'upload', folder: 'team', wide: true },
      { name: 'alt', label: 'Photograph alt text', type: 'text', wide: true },
      { name: 'linkedin', label: 'LinkedIn', type: 'text' },
      { name: 'order', label: 'Order on the page', type: 'number', help: 'Lower numbers come first.' },

      ...triageFields,
    ],
  },
  {
    key: 'mentors',
    related: [{ resource: 'pairings', by: 'mentor', label: 'Pairings' }],
    label: 'Mentors',
    singular: 'mentor',
    group: 'Programmes',
    parent: 'Mentorship',
    icon: 'Users',
    description:
      'Professionals who mentor students. Most arrive as volunteer applications; the application they came from is kept on the record.',
    titleField: 'name',
    searchHint: 'name, email, profession, organisation',
    columns: [
      { name: 'name', label: 'Mentor' },
      { name: 'profession', label: 'Profession' },
      { name: 'organisation', label: 'Organisation' },
      { name: 'mode_display', label: 'Mode', badge: true },
      { name: 'pairing_count', label: 'Pairings', numeric: true },
    ],
    filters: [
      {
        name: 'is_active', label: 'Active', type: 'select',
        options: [{ value: 'true', label: 'Active' }, { value: 'false', label: 'Not active' }],
      },
      { name: 'mode', label: 'Mode', type: 'select', options: MENTOR_MODE_OPTIONS },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
    ],
    fields: [
      { name: 'name', label: 'Name', type: 'text', required: true },
      { name: 'email', label: 'Email', type: 'email' },
      { name: 'phone', label: 'Phone', type: 'tel' },
      { name: 'profession', label: 'Profession', type: 'text', help: 'e.g. Senior Civil Engineer' },
      { name: 'organisation', label: 'Organisation', type: 'text' },
      { name: 'expertise', label: 'Expertise', type: 'text', wide: true, help: 'The fields they can speak to, separated by commas.' },
      { name: 'mode', label: 'How they mentor', type: 'select', options: MENTOR_MODE_OPTIONS },
      { name: 'is_active', label: 'Active', type: 'boolean', default: true },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
      { name: 'office', label: 'Office', type: 'select', options: [], source: 'office', narrowBy: 'country' },
      { name: 'notes', label: 'Notes', type: 'textarea', wide: true },
    ],
  },
  {
    key: 'mentees',
    related: [{ resource: 'pairings', by: 'mentee', label: 'Pairings' }],
    label: 'Mentees',
    singular: 'mentee',
    group: 'Programmes',
    parent: 'Mentorship',
    icon: 'GraduationCap',
    description: 'Students in the mentorship programme, and the school each one is at.',
    titleField: 'name',
    searchHint: 'name, email, school, district',
    columns: [
      { name: 'name', label: 'Mentee' },
      { name: 'school_name', label: 'School' },
      { name: 'class_stream', label: 'Class' },
      { name: 'district', label: 'District' },
      { name: 'pairing_count', label: 'Pairings', numeric: true },
    ],
    filters: [
      {
        name: 'is_active', label: 'Active', type: 'select',
        options: [{ value: 'true', label: 'Active' }, { value: 'false', label: 'Not active' }],
      },
      { name: 'school', label: 'School', type: 'select', options: [], source: 'school' },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
    ],
    fields: [
      { name: 'name', label: 'Name', type: 'text', required: true },
      { name: 'school', label: 'School', type: 'select', options: [], source: 'school' },
      { name: 'class_stream', label: 'Class / stream', type: 'text' },
      { name: 'email', label: 'Email', type: 'email' },
      { name: 'phone', label: 'Phone', type: 'tel' },
      { name: 'guardian_contact', label: 'Parent or guardian contact', type: 'text', wide: true },
      { name: 'interests', label: 'Interests', type: 'text', wide: true },
      { name: 'district', label: 'District', type: 'text' },
      { name: 'is_active', label: 'Active', type: 'boolean', default: true },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
      { name: 'office', label: 'Office', type: 'select', options: [], source: 'office', narrowBy: 'country' },
      { name: 'notes', label: 'Notes', type: 'textarea', wide: true },
    ],
  },
  {
    key: 'pairings',
    label: 'Pairings',
    singular: 'pairing',
    group: 'Programmes',
    parent: 'Mentorship',
    icon: 'ArrowLeftRight',
    description: 'Which mentor is paired with which student, in which cohort, and how it is going.',
    titleField: 'mentee_name',
    searchHint: 'mentor or mentee name',
    columns: [
      { name: 'mentor_name', label: 'Mentor' },
      { name: 'mentee_name', label: 'Mentee' },
      { name: 'cohort_name', label: 'Cohort' },
      { name: 'status_display', label: 'Status', badge: true },
      { name: 'started_on', label: 'Started', date: true },
    ],
    filters: [
      { name: 'status', label: 'Status', type: 'select', options: PAIRING_STATUS_OPTIONS },
      { name: 'cohort', label: 'Cohort', type: 'select', options: [], source: 'cohort' },
    ],
    fields: [
      { name: 'mentor', label: 'Mentor', type: 'select', options: [], source: 'mentor', required: true },
      { name: 'mentee', label: 'Mentee', type: 'select', options: [], source: 'mentee', required: true },
      { name: 'cohort', label: 'Cohort', type: 'select', options: [], source: 'cohort' },
      { name: 'status', label: 'Status', type: 'select', options: PAIRING_STATUS_OPTIONS },
      { name: 'started_on', label: 'Started on', type: 'date' },
      { name: 'ended_on', label: 'Ended on', type: 'date' },
      { name: 'notes', label: 'Notes', type: 'textarea', wide: true },
    ],
  },
  {
    key: 'cohorts',
    related: [{ resource: 'pairings', by: 'cohort', label: 'Pairings' }],
    label: 'Cohorts',
    singular: 'cohort',
    group: 'Programmes',
    parent: 'Mentorship',
    icon: 'CalendarRange',
    description: 'Programme years, such as 2026/27. Pairings and projects belong to one.',
    titleField: 'name',
    searchHint: 'name',
    columns: [
      { name: 'name', label: 'Cohort' },
      { name: 'starts_on', label: 'Starts', date: true },
      { name: 'ends_on', label: 'Ends', date: true },
    ],
    filters: [
      {
        name: 'is_active', label: 'Active', type: 'select',
        options: [{ value: 'true', label: 'Active' }, { value: 'false', label: 'Not active' }],
      },
    ],
    fields: [
      { name: 'name', label: 'Name', type: 'text', required: true, help: 'e.g. 2026/27' },
      { name: 'starts_on', label: 'Starts on', type: 'date' },
      { name: 'ends_on', label: 'Ends on', type: 'date' },
      { name: 'is_active', label: 'Active', type: 'boolean', default: true },
      { name: 'notes', label: 'Notes', type: 'textarea', wide: true },
    ],
  },
  {
    key: 'projects',
    related: [{ resource: 'project-awards', by: 'project', label: 'Awards' }],
    label: 'Projects',
    singular: 'project',
    group: 'Programmes',
    parent: 'Student projects',
    icon: 'FlaskConical',
    description:
      'A student project from proposal through to completion. The stage is the record of where it has got to.',
    titleField: 'title',
    searchHint: 'title, school, mentor',
    columns: [
      { name: 'title', label: 'Project' },
      { name: 'school_name', label: 'School' },
      { name: 'stage_display', label: 'Stage', badge: true },
      { name: 'award_count', label: 'Awards', numeric: true },
      { name: 'country', label: 'Country' },
    ],
    filters: [
      { name: 'stage', label: 'Stage', type: 'select',
        options: [
          { value: 'handbook_released', label: '1. Handbook released' },
          { value: 'project_chosen', label: '2. Project chosen' },
          { value: 'proposal_submitted', label: '3. Proposal submitted' },
          { value: 'under_review', label: '4. Review and feedback' },
          { value: 'research_and_build', label: '5. Research and build' },
          { value: 'school_fair', label: '6. School fair' },
          { value: 'regional_fair', label: '7. Regional fair' },
          { value: 'national_fair', label: '8. National fair' },
          { value: 'completed', label: '9. Completed' },
          { value: 'withdrawn', label: 'Withdrawn' },
        ],
      },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
    ],
    fields: [
      { name: 'title', label: 'Project title', type: 'text', required: true, wide: true },
      { name: 'school', label: 'School', type: 'select', options: [], source: 'school', required: true },
      { name: 'district', label: 'District', type: 'text' },
      { name: 'teacher_mentor', label: 'Teacher or mentor', type: 'text' },
      { name: 'stage', label: 'Stage', type: 'select', required: true,
        options: [
          { value: 'handbook_released', label: '1. Handbook released' },
          { value: 'project_chosen', label: '2. Project chosen' },
          { value: 'proposal_submitted', label: '3. Proposal submitted' },
          { value: 'under_review', label: '4. Review and feedback' },
          { value: 'research_and_build', label: '5. Research and build' },
          { value: 'school_fair', label: '6. School fair' },
          { value: 'regional_fair', label: '7. Regional fair' },
          { value: 'national_fair', label: '8. National fair' },
          { value: 'completed', label: '9. Completed' },
          { value: 'withdrawn', label: 'Withdrawn' },
        ],
      },
      { name: 'review_score', label: 'Review score', type: 'number' },
      { name: 'review_feedback', label: 'Review feedback', type: 'textarea', wide: true },
      { name: 'notes', label: 'Notes', type: 'textarea', wide: true },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
    ],
  },
  {
    key: 'project-awards',
    label: 'Awards & benefits',
    singular: 'award',
    group: 'Programmes',
    parent: 'Student projects',
    icon: 'Trophy',
    description:
      'What students received for their work — placements, prizes, scholarships, equipment. Recorded per award, because one project often earns several.',
    titleField: 'title',
    searchHint: 'award, project, who gave it',
    columns: [
      { name: 'title', label: 'Award' },
      { name: 'kind_display', label: 'Kind', badge: true },
      { name: 'project_title', label: 'Project' },
      { name: 'awarded_on', label: 'Awarded' },
      { name: 'is_delivered', label: 'Received' },
    ],
    filters: [
      { name: 'kind', label: 'Kind', type: 'select',
        options: [
          { value: 'placement', label: 'Placement at a fair' },
          { value: 'prize', label: 'Prize' },
          { value: 'scholarship', label: 'Scholarship' },
          { value: 'equipment', label: 'Equipment' },
          { value: 'certificate', label: 'Certificate' },
          { value: 'mentorship', label: 'Mentorship place' },
          { value: 'other', label: 'Other' },
        ],
      },
      {
        name: 'is_delivered', label: 'Received', type: 'select',
        options: [
          { value: 'true', label: 'Received' },
          { value: 'false', label: 'Promised, not yet received' },
        ],
      },
    ],
    fields: [
      { name: 'project', label: 'Project', type: 'select', options: [], source: 'project', required: true },
      { name: 'kind', label: 'Kind', type: 'select', required: true,
        options: [
          { value: 'placement', label: 'Placement at a fair' },
          { value: 'prize', label: 'Prize' },
          { value: 'scholarship', label: 'Scholarship' },
          { value: 'equipment', label: 'Equipment' },
          { value: 'certificate', label: 'Certificate' },
          { value: 'mentorship', label: 'Mentorship place' },
          { value: 'other', label: 'Other' },
        ],
      },
      { name: 'title', label: 'Award', type: 'text', required: true, wide: true, help: 'e.g. First place, regional fair.' },
      { name: 'description', label: 'Description', type: 'textarea', wide: true },
      { name: 'amount', label: 'Amount', type: 'number', help: 'Only if it carries money.' },
      { name: 'currency', label: 'Currency', type: 'select', options: [], source: 'currency', help: 'Required when there is an amount.' },
      { name: 'awarded_by', label: 'Given by', type: 'text', help: 'The Foundation, a partner, a sponsor.' },
      { name: 'awarded_on', label: 'Awarded on', type: 'date' },
      { name: 'is_delivered', label: 'The student has received it', type: 'boolean', help: 'A scholarship promised and a scholarship paid are different facts.' },
      { name: 'notes', label: 'Notes', type: 'textarea', wide: true },
    ],
  },
  {
    key: 'contact-messages',
    parent: 'Marketing & events',
    label: 'Contact messages',
    singular: 'contact message',
    group: 'Website',
    icon: 'Mail',
    titleField: 'name',
    noCreate: true,
    searchHint: 'name, email, topic, message',
    columns: [
      { name: 'name', label: 'Name' },
      { name: 'email', label: 'Email' },
      { name: 'topic', label: 'Topic' },
      { name: 'status_display', label: 'Status', badge: true },
      { name: 'created_at', label: 'Received', date: true },
    ],
    filters: [{ name: 'status', label: 'Status', type: 'select', options: TRIAGE_OPTIONS }],
    fields: [
      { name: 'name', label: 'Name', type: 'readonly' },
      { name: 'email', label: 'Email', type: 'readonly' },
      { name: 'topic', label: 'Topic', type: 'readonly' },
      { name: 'message', label: 'Message', type: 'readonly', wide: true },
      ...triageFields,
    ],
  },
  {
    key: 'proposals',
    label: 'Applications',
    parent: 'Student projects',
    singular: 'registration',
    // Moved out of the Inbox so the whole lifecycle — application, project,
    // award — sits under one heading rather than starting in a different one.
    group: 'Programmes',
    icon: 'FlaskConical',
    titleField: 'project_title',
    noCreate: true,
    searchHint: 'project, student, school, mentor',
    columns: [
      { name: 'project_title', label: 'Project' },
      { name: 'student_name', label: 'Student' },
      { name: 'school', label: 'School' },
      { name: 'district', label: 'District' },
      { name: 'status_display', label: 'Status', badge: true },
      { name: 'created_at', label: 'Received', date: true },
    ],
    filters: [
      { name: 'status', label: 'Status', type: 'select', options: TRIAGE_OPTIONS },
      { name: 'category', label: 'Category', type: 'select', options: CATEGORY_OPTIONS },
    ],
    fields: [
      { name: 'student_name', label: 'Student', type: 'readonly' },
      { name: 'gender', label: 'Gender', type: 'readonly' },
      { name: 'age', label: 'Age', type: 'readonly' },
      { name: 'class_stream', label: 'Class / stream', type: 'readonly' },
      { name: 'school', label: 'School', type: 'readonly' },
      { name: 'district', label: 'District', type: 'readonly' },
      { name: 'region', label: 'Region', type: 'readonly' },
      { name: 'student_email', label: 'Student email', type: 'readonly' },
      { name: 'student_phone', label: 'Student phone', type: 'readonly' },
      { name: 'guardian_contact', label: 'Guardian contact', type: 'readonly' },
      { name: 'teacher_mentor', label: 'Teacher mentor', type: 'readonly' },
      { name: 'head_teacher', label: 'Head teacher', type: 'readonly' },
      { name: 'project_title', label: 'Project title', type: 'readonly', wide: true },
      { name: 'category_display', label: 'Category', type: 'readonly', wide: true },
      { name: 'project_type', label: 'Project type', type: 'readonly', wide: true },
      { name: 'keywords', label: 'Keywords', type: 'readonly' },
      { name: 'duration', label: 'Estimated duration', type: 'readonly' },
      { name: 'team_size', label: 'Individual or team', type: 'readonly' },
      { name: 'summary', label: 'The problem', type: 'readonly', wide: true },
      { name: 'declaration', label: 'Declaration confirmed', type: 'readonly' },
      ...triageFields,
    ],
  },
  {
    key: 'subscribers',
    label: 'Subscribers',
    singular: 'subscriber',
    group: 'Website',
    parent: 'Website/Newsletter',
    icon: 'AtSign',
    titleField: 'email',
    searchHint: 'email, source',
    columns: [
      { name: 'email', label: 'Email' },
      { name: 'status_display', label: 'Status', badge: true },
      { name: 'source', label: 'Source' },
      { name: 'created_at', label: 'Signed up', date: true },
    ],
    filters: [
      {
        name: 'status',
        label: 'Status',
        type: 'select',
        options: [
          { value: 'subscribed', label: 'Subscribed' },
          { value: 'unsubscribed', label: 'Unsubscribed' },
          { value: 'bounced', label: 'Bounced' },
        ],
      },
    ],
    fields: [
      { name: 'email', label: 'Email', type: 'email', required: true },
      {
        name: 'status',
        label: 'Status',
        type: 'select',
        options: [
          { value: 'subscribed', label: 'Subscribed' },
          { value: 'unsubscribed', label: 'Unsubscribed' },
          { value: 'bounced', label: 'Bounced' },
        ],
      },
      { name: 'source', label: 'Source', type: 'text' },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
      { name: 'unsubscribed_at', label: 'Unsubscribed on', type: 'readonly' },
    ],
  },
  {
    key: 'donations',
    label: 'Donations & gifts',
    parent: 'Fundraising',
    singular: 'gift',
    group: 'Giving',
    icon: 'HeartHandshake',
    description:
      'Every gift, however it arrived. Card payments are mirrored from Stripe and cannot be edited here; a cheque, transfer, pledge or gift in kind is recorded by hand.',
    titleField: 'donor_name',
    searchHint: 'donor name, email, designation, Stripe id',
    columns: [
      { name: 'received_on', label: 'Received', date: true },
      { name: 'donor_name', label: 'Donor' },
      { name: 'amount_display', label: 'Amount', numeric: true },
      { name: 'gift_type_display', label: 'Kind' },
      { name: 'source_display', label: 'Recorded' },
      { name: 'status_display', label: 'Status', badge: true },
    ],
    filters: [
      {
        name: 'source', label: 'How it arrived', type: 'select',
        options: [
          { value: 'online', label: 'Online (Stripe)' },
          { value: 'offline', label: 'Recorded by hand' },
        ],
      },
      {
        name: 'status', label: 'Status', type: 'select',
        options: [
          { value: 'received', label: 'Received' },
          { value: 'succeeded', label: 'Succeeded' },
          { value: 'pledged', label: 'Pledged' },
          { value: 'pending', label: 'Pending' },
          { value: 'failed', label: 'Failed' },
          { value: 'refunded', label: 'Refunded' },
        ],
      },
      {
        name: 'gift_type', label: 'Kind', type: 'select',
        options: [
          { value: 'one_off', label: 'One-off gift' },
          { value: 'recurring', label: 'Recurring gift' },
          { value: 'pledge', label: 'Pledge' },
          { value: 'in_kind', label: 'In kind' },
          { value: 'grant', label: 'Grant' },
        ],
      },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
    ],
    fields: [
      { name: 'donor_name', label: 'Donor', type: 'text', wide: true },
      { name: 'donor_email', label: 'Email', type: 'email', wide: true },
      { name: 'amount_major', label: 'Amount', type: 'number', required: true },
      { name: 'currency', label: 'Currency', type: 'select', options: CURRENCY_OPTIONS, source: 'currency' },
      { name: 'received_on', label: 'Received on', type: 'date', help: 'When the money arrived, not when it was typed in.' },
      {
        name: 'gift_type', label: 'Kind of gift', type: 'select',
        options: [
          { value: 'one_off', label: 'One-off gift' },
          { value: 'recurring', label: 'Recurring gift' },
          { value: 'pledge', label: 'Pledge' },
          { value: 'in_kind', label: 'In kind' },
          { value: 'grant', label: 'Grant' },
        ],
      },
      {
        name: 'status', label: 'Status', type: 'select',
        help: 'A pledge is a promise and is not counted until it is received.',
        options: [
          { value: 'received', label: 'Received' },
          { value: 'pledged', label: 'Pledged' },
          { value: 'refunded', label: 'Refunded' },
        ],
      },
      {
        name: 'payment_method', label: 'How it was paid', type: 'select',
        options: [
          { value: '', label: 'Not recorded' },
          { value: 'bank', label: 'Bank transfer' },
          { value: 'mobile', label: 'Mobile money' },
          { value: 'cheque', label: 'Cheque' },
          { value: 'cash', label: 'Cash' },
          { value: 'card', label: 'Card' },
          { value: 'in_kind', label: 'In kind' },
          { value: 'other', label: 'Other' },
        ],
      },
      { name: 'designation', label: 'What it is for', type: 'text', wide: true, help: 'Blank means unrestricted.' },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country', help: 'Which office it is credited to.' },
      {
        name: 'receipt_status', label: 'Receipt', type: 'select',
        options: [
          { value: 'not_sent', label: 'Not sent' },
          { value: 'sent', label: 'Sent' },
          { value: 'not_required', label: 'Not required' },
        ],
      },
      { name: 'receipt_sent_on', label: 'Receipt sent on', type: 'date' },
      { name: 'notes', label: 'Notes', type: 'textarea', wide: true },

      // Stripe's own record. Shown so a card gift can be traced, never edited:
      // changing it here would leave a total that disagrees with the processor.
      { name: 'source_display', label: 'How it arrived', type: 'readonly' },
      { name: 'recorded_by_name', label: 'Recorded by', type: 'readonly' },
      { name: 'amount_display', label: 'Amount as stored', type: 'readonly' },
      { name: 'livemode', label: 'Live mode', type: 'readonly' },
      { name: 'stripe_session_id', label: 'Stripe session', type: 'readonly', wide: true },
      { name: 'stripe_payment_intent', label: 'Payment intent', type: 'readonly', wide: true },
      { name: 'receipt_url', label: 'Stripe receipt', type: 'readonly', wide: true },
      { name: 'created_at', label: 'Entered', type: 'readonly' },
    ],
  },
  {
    key: 'grants',
    label: 'Grants',
    parent: 'Fundraising',
    singular: 'grant',
    group: 'Giving',
    icon: 'Landmark',
    description:
      'Grants the Foundation is pursuing, from first sight to the final report: whose it is, when it closes, what was asked for and what was awarded.',
    titleField: 'name',
    searchHint: 'grant, funder, what it funds',
    columns: [
      { name: 'name', label: 'Grant' },
      { name: 'funder', label: 'Funder' },
      { name: 'stage_display', label: 'Stage', badge: true },
      { name: 'deadline', label: 'Deadline', date: true },
      { name: 'currency', label: 'Cur.' },
      { name: 'amount_requested', label: 'Requested', numeric: true },
      { name: 'amount_awarded', label: 'Awarded', numeric: true },
    ],
    filters: [
      { name: 'stage', label: 'Stage', type: 'select', options: GRANT_STAGE_OPTIONS },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
    ],
    fields: [
      { name: 'name', label: 'Grant', type: 'text', required: true, wide: true },
      { name: 'funder', label: 'Funder', type: 'text' },
      { name: 'stage', label: 'Stage', type: 'select', options: GRANT_STAGE_OPTIONS },
      { name: 'deadline', label: 'Deadline', type: 'date' },
      { name: 'lead', label: 'Lead', type: 'select', options: [], source: 'staff' },
      { name: 'amount_requested', label: 'Amount requested', type: 'number' },
      { name: 'amount_awarded', label: 'Amount awarded', type: 'number' },
      { name: 'currency', label: 'Currency', type: 'select', options: CURRENCY_OPTIONS, source: 'currency' },
      { name: 'submitted_on', label: 'Submitted on', type: 'date' },
      { name: 'decision_on', label: 'Decision on', type: 'date' },
      { name: 'report_due', label: 'Report due', type: 'date' },
      { name: 'programme', label: 'Programme it would fund', type: 'text' },
      { name: 'what_it_funds', label: 'What the funder funds', type: 'text', wide: true },
      { name: 'typical_award', label: 'Typical award', type: 'text' },
      { name: 'contact', label: 'Contact person', type: 'text' },
      { name: 'email', label: 'Email', type: 'email' },
      { name: 'phone', label: 'Phone', type: 'tel' },
      { name: 'website', label: 'Website', type: 'text' },
      { name: 'document', label: 'Proposal document', type: 'upload', folder: 'grants', wide: true },
      { name: 'document_link', label: 'Link to the document', type: 'text', wide: true },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
      { name: 'notes', label: 'Notes', type: 'textarea', wide: true },
    ],
  },
  {
    key: 'programmes',
    label: 'Programmes',
    singular: 'programme',
    group: 'Website',
    icon: 'GraduationCap',
    description:
      'The programme cards and the pathway strip on /programs. The long-form pages keep their own layouts.',
    titleField: 'name',
    searchHint: 'name, tagline, summary',
    columns: [
      { name: 'thumbnail', label: '', thumb: true },
      { name: 'name', label: 'Programme' },
      { name: 'tagline', label: 'Tagline' },
      { name: 'pathway_stage', label: 'Pathway stage' },
      { name: 'order', label: 'Order', numeric: true },
      { name: 'is_published', label: 'Published' },
    ],
    filters: [
      {
        name: 'is_published',
        label: 'Published',
        type: 'select',
        options: [
          { value: 'true', label: 'Published' },
          { value: 'false', label: 'Hidden' },
        ],
      },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
    ],
    fields: [
      { name: 'name', label: 'Programme name', type: 'text', required: true, wide: true },
      { name: 'slug', label: 'Slug', type: 'text', help: 'Left blank, it is made from the name.' },
      { name: 'tagline', label: 'Tagline', type: 'text', wide: true, help: 'The short line under the title on the card.' },
      { name: 'summary', label: 'Card text', type: 'textarea', wide: true, required: true, help: 'One or two sentences.' },
      { name: 'href', label: 'Links to', type: 'text', help: 'e.g. /youth-stem. Blank if it has no page yet.' },
      { name: 'image', label: 'Card image', type: 'upload', folder: 'programmes', wide: true, help: 'Upload one, or type a path already under /public.' },
      { name: 'image_alt', label: 'Image alt text', type: 'text', wide: true },
      { name: 'icon', label: 'Icon', type: 'text', help: 'e.g. users, globe, book-open, award.' },
      { name: 'pathway_stage', label: 'Pathway stage', type: 'text', help: 'e.g. Inspire. Blank keeps it out of the pathway strip.' },
      { name: 'pathway_label', label: 'Pathway name', type: 'text', help: 'Shown in the pathway strip. Defaults to the programme name.' },
      { name: 'order', label: 'Order', type: 'number' },
      { name: 'is_published', label: 'Published', type: 'boolean' },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
    ],
  },
  {
    key: 'page-blocks',
    parent: 'Website',
    label: 'Website copy',
    singular: 'block',
    group: 'Website',
    icon: 'FileText',
    description:
      'Wording on the hand-built pages — About, Impact, Uganda, South Sudan. Layout stays in the design; only the words are edited here. Unpublish a block to fall back to the built-in text.',
    titleField: 'key',
    searchHint: 'page, key, text',
    // Page copy is words on a page; seeing the page is the only way to know
    // whether the words fit it.
    preview: { basePath: '/preview/page', field: 'page' },
    columns: [
      { name: 'page', label: 'Page' },
      { name: 'label', label: 'What it is' },
      { name: 'key', label: 'Key' },
      { name: 'is_published', label: 'In use' },
    ],
    filters: [
      // `section`, not `page`: the list always sends `page=1` for pagination,
      // and a filter of the same name swallowed every request.
      { name: 'section', label: 'Page', type: 'text', help: 'e.g. about, uganda, impact.' },
      {
        name: 'is_published',
        label: 'In use',
        type: 'select',
        options: [
          { value: 'true', label: 'In use' },
          { value: 'false', label: 'Falling back' },
        ],
      },
    ],
    fields: [
      {
        name: 'page',
        label: 'Page',
        type: 'text',
        required: true,
        lockedAfterCreate: true,
        help: 'Which page the block belongs to, e.g. about. Fixed once created — with the key, it is what the page looks the block up by.',
      },
      {
        name: 'key',
        label: 'Key',
        type: 'text',
        required: true,
        lockedAfterCreate: true,
        help: 'Which piece of the page this replaces, e.g. hero.heading. Set when the block is created and fixed after that — the page asks for this exact key, so changing it would stop the block applying rather than rename anything.',
      },
      { name: 'label', label: 'What it is', type: 'text', wide: true, help: 'Plain words, for whoever edits it next.' },
      { name: 'value', label: 'Text', type: 'textarea', wide: true },
      { name: 'is_published', label: 'In use', type: 'boolean', help: 'Off falls back to the text built into the page.' },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
    ],
  },
  {
    key: 'job-postings',
    label: 'Positions',
    singular: 'position',
    group: 'Website',
    parent: 'Website/Hiring',
    icon: 'Briefcase',
    description:
      'Vacancies on the careers page. Closing a position takes it off the site; it is never deleted, because applications on file refer to it.',
    titleField: 'title',
    searchHint: 'title, summary',
    columns: [
      { name: 'title', label: 'Position' },
      { name: 'employment_type_display', label: 'Type' },
      { name: 'office_name', label: 'Office' },
      { name: 'application_count', label: 'Applications', numeric: true },
      { name: 'is_open', label: 'Open' },
    ],
    filters: [
      {
        name: 'is_open', label: 'Open', type: 'select',
        options: [
          { value: 'true', label: 'Open' },
          { value: 'false', label: 'Closed' },
        ],
      },
      { name: 'employment_type', label: 'Type', type: 'select',
        options: [
          { value: 'full_time', label: 'Full time' },
          { value: 'part_time', label: 'Part time' },
          { value: 'contract', label: 'Contract' },
          { value: 'internship', label: 'Internship' },
          { value: 'volunteer', label: 'Volunteer' },
        ],
      },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
    ],
    fields: [
      { name: 'title', label: 'Job title', type: 'text', required: true, wide: true },
      { name: 'slug', label: 'Slug', type: 'text', help: 'Left blank, it is made from the title.' },
      { name: 'employment_type', label: 'Employment type', type: 'select', required: true,
        options: [
          { value: 'full_time', label: 'Full time' },
          { value: 'part_time', label: 'Part time' },
          { value: 'contract', label: 'Contract' },
          { value: 'internship', label: 'Internship' },
          { value: 'volunteer', label: 'Volunteer' },
        ],
      },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
      { name: 'office', label: 'Office', type: 'select', options: [], source: 'office', narrowBy: 'country', help: 'Narrows to the chosen country.' },
      { name: 'summary', label: 'Summary', type: 'textarea', wide: true, required: true, help: 'One or two sentences. This is the card on the careers page.' },
      { name: 'description', label: 'Full description', type: 'textarea', wide: true },
      { name: 'responsibilities', label: 'What the role involves', type: 'textarea', wide: true, help: 'One per line. Shown as a list.' },
      { name: 'requirements', label: 'What we are looking for', type: 'textarea', wide: true, help: 'One per line. Shown as a list.' },
      { name: 'posted_on', label: 'Posted on', type: 'date' },
      { name: 'order', label: 'Order', type: 'number' },
      { name: 'is_open', label: 'Open — shown on the careers page', type: 'boolean' },
    ],
  },
  {
    key: 'job-applications',
    label: 'Applications',
    singular: 'application',
    group: 'Website',
    parent: 'Website/Hiring',
    icon: 'UserSearch',
    description:
      'Everyone who has applied, and how far they have got. Every stage change is recorded in the activity log.',
    titleField: 'name',
    searchHint: 'name, email, position',
    columns: [
      { name: 'name', label: 'Applicant' },
      { name: 'posting_title', label: 'Position' },
      { name: 'stage_display', label: 'Stage', badge: true },
      { name: 'email', label: 'Email' },
      { name: 'created_at', label: 'Applied', date: true },
    ],
    filters: [
      { name: 'stage', label: 'Stage', type: 'select',
        options: [
          { value: 'new', label: 'New' },
          { value: 'screening', label: 'Screening' },
          { value: 'interview', label: 'Interview' },
          { value: 'offer', label: 'Offer' },
          { value: 'hired', label: 'Hired' },
          { value: 'rejected', label: 'Not taken forward' },
          { value: 'withdrawn', label: 'Withdrawn' },
        ],
      },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
    ],
    fields: [
      { name: 'name', label: 'Applicant', type: 'text', required: true, wide: true },
      { name: 'email', label: 'Email', type: 'text', required: true },
      { name: 'phone', label: 'Phone', type: 'tel' },
      { name: 'posting_title', label: 'Applied for', type: 'readonly', wide: true },
      { name: 'stage', label: 'Stage', type: 'select', required: true,
        options: [
          { value: 'new', label: 'New' },
          { value: 'screening', label: 'Screening' },
          { value: 'interview', label: 'Interview' },
          { value: 'offer', label: 'Offer' },
          { value: 'hired', label: 'Hired' },
          { value: 'rejected', label: 'Not taken forward' },
          { value: 'withdrawn', label: 'Withdrawn' },
        ],
      },
      { name: 'cv', label: 'CV', type: 'upload', folder: 'cv', wide: true },
      { name: 'cover_letter', label: 'Covering letter', type: 'textarea', wide: true },
      { name: 'notes', label: 'Internal notes', type: 'textarea', wide: true, help: 'Never shown to the applicant.' },
      { name: 'decided_at', label: 'Decided', type: 'readonly' },
      { name: 'decided_by_name', label: 'Decided by', type: 'readonly' },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
    ],
  },
  {
    key: 'newsletters',
    label: 'Newsletters',
    singular: 'newsletter',
    group: 'Website',
    parent: 'Website/Newsletter',
    icon: 'Mail',
    description:
      'The newsletter is a PDF; the email is a covering note pointing at it. A campaign is frozen once anyone has received it.',
    titleField: 'subject',
    searchHint: 'subject, issue, note',
    columns: [
      { name: 'thumbnail', label: '', thumb: true },
      { name: 'subject', label: 'Subject' },
      { name: 'status_display', label: 'Status', badge: true },
      { name: 'sent_count', label: 'Sent', numeric: true },
      { name: 'is_public', label: 'On site' },
      { name: 'sent_at', label: 'Sent at' },
    ],
    filters: [
      {
        name: 'status',
        label: 'Status',
        type: 'select',
        options: [
          { value: 'draft', label: 'Draft' },
          { value: 'sending', label: 'Sending' },
          { value: 'sent', label: 'Sent' },
          { value: 'failed', label: 'Failed' },
        ],
      },
      { name: 'country', label: 'Audience', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
    ],
    fields: [
      { name: 'subject', label: 'Email subject', type: 'text', required: true, wide: true },
      { name: 'issue_label', label: 'Issue', type: 'text', help: 'e.g. August 2026.' },
      { name: 'published_on', label: 'Issue date', type: 'date' },
      {
        name: 'pdf',
        label: 'Newsletter PDF',
        type: 'upload',
        folder: 'newsletter',
        wide: true,
        help: 'The newsletter itself. Upload it, or type a path already under /public.',
      },
      {
        name: 'cover_image',
        label: 'Cover image',
        type: 'upload',
        folder: 'newsletter',
        wide: true,
        help: 'Optional. Shown in the email above the link.',
      },
      { name: 'country', label: 'Audience', type: 'select', options: COUNTRY_OPTIONS, source: 'country', help: 'Global goes to every subscribed address.' },
      { name: 'preheader', label: 'Preview line', type: 'text', wide: true, help: 'The grey line after the subject in an inbox.' },
      { name: 'is_public', label: 'Publish on the website', type: 'boolean', help: 'Sending it and publishing it are separate decisions.' },
      { name: 'body', label: 'Covering note', type: 'textarea', wide: true, help: 'Optional. A short line or two above the link. Markdown.' },
    ],
  },
  {
    key: 'news',
    parent: 'Website',
    label: 'News stories',
    singular: 'story',
    group: 'Website',
    icon: 'Newspaper',
    titleField: 'title',
    searchHint: 'title, excerpt, body',
    columns: [
      { name: 'thumbnail', label: '', thumb: true },
      { name: 'title', label: 'Title' },
      { name: 'category', label: 'Category' },
      { name: 'date', label: 'Date' },
      { name: 'is_published', label: 'Published' },
    ],
    filters: [
      {
        name: 'is_published',
        label: 'Published',
        type: 'select',
        options: [
          { value: 'true', label: 'Published' },
          { value: 'false', label: 'Draft' },
        ],
      },
    ],
    fields: [
      { name: 'title', label: 'Title', type: 'text', required: true, wide: true },
      { name: 'slug', label: 'Slug', type: 'text', help: 'Left blank, it is made from the title.' },
      { name: 'category', label: 'Category', type: 'text', required: true },
      { name: 'date', label: 'Date', type: 'date', required: true },
      { name: 'reading_time', label: 'Reading time', type: 'text' },
      { name: 'is_published', label: 'Published', type: 'boolean' },
      { name: 'excerpt', label: 'Standfirst', type: 'textarea', wide: true, required: true },
      { name: 'body', label: 'Body (Markdown)', type: 'textarea', wide: true, required: true },
      { name: 'image', label: 'Lead image', type: 'upload', folder: 'news', wide: true, help: 'Upload one, or type a path already under /public. Optional — better none than a stock photo.' },
      { name: 'image_alt', label: 'Image alt text', type: 'text', wide: true },
      { name: 'caption', label: 'Caption', type: 'text', wide: true },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
    ],
  },
  {
    key: 'team',
    parent: 'People & HR',
    related: [{ resource: 'salaries', by: 'person', label: 'Pay' }],
    label: 'Team members',
    singular: 'team member',
    group: 'Operations',
    icon: 'Contact',
    description:
      'Everyone who works with the Foundation: what the website shows about them, and what employment needs to record. One record per person, rather than a team page and a staff list that drift apart — being shown on the website is a setting here, not a separate list.',
    titleField: 'name',
    searchHint: 'name, role, department, bio',
    columns: [
      { name: 'thumbnail', label: '', thumb: true },
      { name: 'name', label: 'Name' },
      { name: 'role', label: 'Role' },
      { name: 'department_display', label: 'Department' },
      { name: 'standing_display', label: 'Standing', badge: true },
      { name: 'is_published', label: 'On the website' },
    ],
    filters: [
      {
        name: 'group',
        label: 'Group',
        type: 'select',
        options: [
          { value: 'leadership', label: 'Leadership' },
          { value: 'mentors', label: 'Mentors' },
          { value: 'volunteers', label: 'Outstanding volunteers' },
        ],
      },
      { name: 'department', label: 'Department', type: 'select', options: DEPARTMENT_OPTIONS },
      { name: 'standing', label: 'Standing', type: 'select', options: STANDING_OPTIONS },
    ],
    fields: [
      {
        name: 'account', label: 'Dashboard account', type: 'select', options: [], source: 'staff',
        wide: true,
        help: 'The login this person signs in with. Linking one only joins the two records — what they may open is set on the access record itself.',
      },
      { name: 'name', label: 'Name', type: 'text', required: true },
      { name: 'role', label: 'Role', type: 'select', options: ROLE_OPTIONS, required: true },
      {
        name: 'group',
        label: 'Group',
        type: 'select',
        options: [
          { value: 'leadership', label: 'Leadership' },
          { value: 'mentors', label: 'Mentors' },
          { value: 'volunteers', label: 'Outstanding volunteers' },
        ],
      },
      { name: 'order', label: 'Order', type: 'number' },
      { name: 'is_published', label: 'Published', type: 'boolean' },
      { name: 'image', label: 'Portrait', type: 'upload', folder: 'team', wide: true },
      { name: 'alt', label: 'Alt text', type: 'text', wide: true },
      { name: 'focus', label: 'Image focus', type: 'text', help: "CSS object-position, e.g. 'center 20%'." },
      { name: 'linkedin', label: 'LinkedIn', type: 'text' },
      { name: 'email', label: 'Email', type: 'email' },
      { name: 'bio', label: 'Bio', type: 'textarea', wide: true },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },

      { name: 'department', label: 'Department', type: 'select', options: DEPARTMENT_OPTIONS },
      {
        name: 'employment_type', label: 'On what basis', type: 'select',
        options: EMPLOYMENT_TYPE_OPTIONS,
        help: 'An advisor or a volunteer belongs here too, not only paid staff.',
      },
      { name: 'standing', label: 'Standing', type: 'select', options: STANDING_OPTIONS },
      { name: 'started_on', label: 'Started', type: 'date' },
      { name: 'ended_on', label: 'Ended', type: 'date', help: 'Left blank while they are still here.' },
      { name: 'phone', label: 'Phone', type: 'tel' },
      {
        name: 'manager', label: 'Reports to', type: 'select', options: [], source: 'team',
        help: 'Who they report to.',
      },
    ],
  },
  {
    key: 'magazine',
    parent: 'Website',
    label: 'Magazine issues',
    singular: 'issue',
    group: 'Website',
    icon: 'BookOpen',
    titleField: 'name',
    searchHint: 'name, label, summary',
    columns: [
      { name: 'published_on', label: 'Issue date' },
      { name: 'thumbnail', label: '', thumb: true },
      { name: 'name', label: 'Issue' },
      { name: 'label', label: 'Cover line' },
      { name: 'status_display', label: 'Status', badge: true },
      { name: 'order', label: 'Order', numeric: true },
    ],
    fields: [
      { name: 'published_on', label: 'Issue date', type: 'date', help: 'The most recent issue leads the magazine page.' },
      { name: 'issue_id', label: 'Issue id', type: 'text', required: true, help: 'e.g. 2026' },
      { name: 'label', label: 'Cover line', type: 'text', required: true, help: 'As printed, e.g. 11/2026' },
      { name: 'name', label: 'Name in prose', type: 'text', required: true },
      {
        name: 'status',
        label: 'Status',
        type: 'select',
        options: [
          { value: 'published', label: 'Published' },
          { value: 'in-production', label: 'In production' },
        ],
      },
      { name: 'order', label: 'Order', type: 'number', help: 'Lowest is featured.' },
      { name: 'summary', label: 'Summary', type: 'textarea', wide: true },
      { name: 'cover', label: 'Cover', type: 'upload', folder: 'magazine', wide: true },
      { name: 'cover_alt', label: 'Cover alt text', type: 'text', wide: true },
      { name: 'wrap', label: 'Full cover wrap', type: 'upload', folder: 'magazine', wide: true, help: 'Back cover, spine and front, where one exists.' },
      { name: 'wrap_alt', label: 'Wrap alt text', type: 'text', wide: true },
      { name: 'file_href', label: 'Download file', type: 'upload', folder: 'magazine', wide: true },
      { name: 'file_filename', label: 'Saved filename', type: 'text' },
      { name: 'file_size', label: 'File size', type: 'text' },
      {
        name: 'file_contains',
        label: 'What the file holds',
        type: 'select',
        help: 'The page uses this so it never offers a cover as though it were the full issue.',
        options: [
          { value: '', label: '—' },
          { value: 'Full issue', label: 'Full issue' },
          { value: 'Cover', label: 'Cover' },
        ],
      },
      { name: 'epigraph_quote', label: 'Epigraph', type: 'textarea', wide: true, help: 'The quotation carried on the back cover.' },
      { name: 'epigraph_attribution', label: 'Attributed to', type: 'text' },
      { name: 'epigraph_source', label: 'Source', type: 'text' },
      {
        name: 'stories',
        label: 'What this issue covers',
        type: 'list',
        wide: true,
        addLabel: 'Add a cover story',
        help: 'Shown on the magazine page as the contents of the issue.',
        itemFields: [
          { name: 'title', label: 'Title' },
          { name: 'blurb', label: 'Blurb', type: 'textarea' },
        ],
      },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
    ],
  },
  {
    key: 'stats',
    parent: 'Website',
    label: 'Home page figures',
    singular: 'figure',
    group: 'Website',
    icon: 'TrendingUp',
    description:
      'The counters on the home page. Edited rather than counted — these are real-world totals, not row counts.',
    titleField: 'label',
    searchHint: 'label, note',
    columns: [
      { name: 'label', label: 'Figure' },
      { name: 'value', label: 'Value', numeric: true },
      { name: 'suffix', label: 'Suffix' },
      { name: 'order', label: 'Order', numeric: true },
      { name: 'is_published', label: 'Shown' },
    ],
    fields: [
      { name: 'label', label: 'Label', type: 'text', required: true, wide: true },
      { name: 'value', label: 'Value', type: 'number', required: true },
      { name: 'suffix', label: 'Suffix', type: 'text', help: "e.g. + for '120+'." },
      { name: 'order', label: 'Order', type: 'number' },
      { name: 'is_published', label: 'Shown on the home page', type: 'boolean' },
      { name: 'country', label: 'Country', type: 'select', options: [], source: 'country' },
      { name: 'note', label: 'Where this figure comes from', type: 'textarea', wide: true, help: 'Internal. Worth recording so the next person can check it.' },
    ],
  },
  {
    key: 'documents',
    related: [{ resource: 'document-editions', by: 'document', label: 'Editions' }],
    label: 'All documents',
    singular: 'document',
    group: 'Operations',
    parent: 'Documents',
    icon: 'FileStack',
    description:
      'Handbooks, policies, forms and reports. The document is the enduring thing; each version of it is an edition.',
    titleField: 'title',
    searchHint: 'title, description',
    columns: [
      { name: 'thumbnail', label: '', thumb: true },
      { name: 'title', label: 'Document' },
      { name: 'category_display', label: 'Category' },
      { name: 'current_version', label: 'Current edition' },
      { name: 'edition_count', label: 'Editions', numeric: true },
      { name: 'is_public', label: 'On website' },
    ],
    filters: [
      {
        name: 'category', label: 'Category', type: 'select',
        options: [
          { value: 'handbook', label: 'Handbook' },
          { value: 'policy', label: 'Policy' },
          { value: 'form', label: 'Form' },
          { value: 'report', label: 'Report' },
          { value: 'template', label: 'Template' },
          { value: 'governance', label: 'Governance' },
          { value: 'finance', label: 'Finance' },
          { value: 'other', label: 'Other' },
        ],
      },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
      { name: 'office', label: 'Office', type: 'select', options: [], source: 'office' },
      {
        name: 'is_archived', label: 'Archived', type: 'select',
        options: [
          { value: 'false', label: 'In use' },
          { value: 'true', label: 'Archived' },
        ],
      },
    ],
    fields: [
      { name: 'title', label: 'Title', type: 'text', required: true, wide: true },
      { name: 'slug', label: 'Slug', type: 'text', help: 'Left blank, it is made from the title.' },
      {
        name: 'category', label: 'Category', type: 'select', required: true,
        options: [
          { value: 'handbook', label: 'Handbook' },
          { value: 'policy', label: 'Policy' },
          { value: 'form', label: 'Form' },
          { value: 'report', label: 'Report' },
          { value: 'template', label: 'Template' },
          { value: 'governance', label: 'Governance' },
          { value: 'finance', label: 'Finance' },
          { value: 'other', label: 'Other' },
        ],
      },
      { name: 'description', label: 'What it is for', type: 'textarea', wide: true },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
      { name: 'office', label: 'Office', type: 'select', options: [], source: 'office', narrowBy: 'country', help: 'Narrows to the chosen country.' },
      { name: 'owner', label: 'Owner', type: 'select', options: [], source: 'staff', help: 'Who keeps this current.' },
      { name: 'is_public', label: 'Published on the website', type: 'boolean', help: 'Leave off for anything internal.' },
      { name: 'is_archived', label: 'Archived', type: 'boolean', help: 'Keeps it out of the way without destroying it.' },
      { name: 'notes', label: 'Notes', type: 'textarea', wide: true },
    ],
  },
  {
    key: 'document-editions',
    label: 'Editions',
    singular: 'edition',
    group: 'Operations',
    parent: 'Documents',
    icon: 'Layers',
    description:
      'Every version of every document. Replacing an edition never destroys the one before it, so which version was in force stays answerable.',
    titleField: 'version',
    searchHint: 'version, document, summary',
    columns: [
      { name: 'thumbnail', label: '', thumb: true },
      { name: 'document_title', label: 'Document' },
      { name: 'version', label: 'Edition' },
      { name: 'effective_date', label: 'In force from' },
      { name: 'is_current', label: 'Current' },
      { name: 'uploaded_by_name', label: 'Added by' },
    ],
    filters: [
      { name: 'document', label: 'Document', type: 'select', options: [], source: 'document' },
      {
        name: 'is_current', label: 'Current', type: 'select',
        options: [
          { value: 'true', label: 'Current edition' },
          { value: 'false', label: 'Superseded' },
        ],
      },
    ],
    fields: [
      { name: 'document', label: 'Document', type: 'select', options: [], source: 'document', required: true },
      { name: 'version', label: 'Edition', type: 'text', required: true, help: 'How it is referred to, e.g. 2026/27 or v2.1.' },
      { name: 'file', label: 'File', type: 'upload', folder: 'documents', wide: true, help: 'Upload the file, or give a link below if it lives in Drive or OneDrive.' },
      { name: 'external_url', label: 'Link instead', type: 'text', wide: true },
      { name: 'effective_date', label: 'In force from', type: 'date' },
      { name: 'is_current', label: 'This is the current edition', type: 'boolean', help: 'Only one per document.' },
      { name: 'summary', label: 'What changed', type: 'textarea', wide: true },
    ],
  },
  {
    key: 'countries',
    related: [{ resource: 'offices', by: 'country', label: 'Offices' }],
    label: 'Countries',
    singular: 'country',
    group: 'Operations',
    parent: 'Compliance & offices',
    icon: 'Globe',
    description:
      'Where the Foundation operates. Country and currency choices everywhere else are drawn from here.',
    titleField: 'name',
    searchHint: 'name, code, currency',
    columns: [
      { name: 'name', label: 'Country' },
      { name: 'code', label: 'Code' },
      { name: 'currency_code', label: 'Currency' },
      { name: 'main_office', label: 'Main office' },
      { name: 'order', label: 'Order', numeric: true },
      { name: 'is_active', label: 'Active' },
    ],
    fields: [
      { name: 'name', label: 'Country', type: 'text', required: true },
      { name: 'code', label: 'Two-letter code', type: 'text', required: true, help: "Matches the country stored on other records. 'GL' is reserved for Global." },
      { name: 'currency_code', label: 'Currency code', type: 'text', required: true, help: 'ISO 4217, e.g. UGX.' },
      { name: 'currency_symbol', label: 'Currency symbol', type: 'text' },
      { name: 'order', label: 'Order', type: 'number' },
      { name: 'is_active', label: 'Active', type: 'boolean', default: true },
      { name: 'notes', label: 'Notes', type: 'textarea', wide: true },
    ],
  },
  {
    key: 'expenses',
    label: 'Expenses',
    singular: 'expense',
    group: 'Giving',
    parent: 'Finance',
    icon: 'Receipt',
    description:
      'Money that has gone out. The accounting figures on the overview are read from here. A compound expense, such as a trip, also lists the entries it was made of.',
    titleField: 'name',
    searchHint: 'what it was, description, programme',
    columns: [
      { name: 'name', label: 'Expense' },
      { name: 'incurred_on', label: 'Date', date: true },
      { name: 'category', label: 'Category' },
      { name: 'currency', label: 'Cur.' },
      { name: 'amount', label: 'Amount', numeric: true },
      { name: 'approval_display', label: 'Approval', badge: true },
      { name: 'paid_by_name', label: 'Paid by' },
    ],
    filters: [
      { name: 'approval', label: 'Approval', type: 'select', options: EXPENSE_APPROVAL_OPTIONS },
      { name: 'category', label: 'Category', type: 'select', options: EXPENSE_CATEGORY_OPTIONS },
      { name: 'currency', label: 'Currency', type: 'select', options: CURRENCY_OPTIONS, source: 'currency' },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
    ],
    fields: [
      { name: 'name', label: 'What it was', type: 'text', required: true, wide: true },
      { name: 'incurred_on', label: 'Date incurred', type: 'date', required: true },
      { name: 'category', label: 'Category', type: 'select', options: EXPENSE_CATEGORY_OPTIONS },
      { name: 'amount', label: 'Amount', type: 'number', required: true, help: 'What was spent. For a compound expense, the entries may itemise less than this, never more.' },
      { name: 'currency', label: 'Currency', type: 'select', options: CURRENCY_OPTIONS, source: 'currency' },
      { name: 'kind', label: 'Type', type: 'select', options: EXPENSE_KIND_OPTIONS },
      {
        name: 'lines', label: 'Entries', type: 'expenseLines', wide: true,
        showWhen: { field: 'kind', value: 'compound' },
      },
      { name: 'paid_by', label: 'Paid by', type: 'select', options: [], source: 'staff' },
      { name: 'approval', label: 'Approval', type: 'select', options: EXPENSE_APPROVAL_OPTIONS },
      { name: 'priority', label: 'Priority', type: 'select', options: PRIORITY_OPTIONS },
      { name: 'programme', label: 'Project or programme', type: 'text' },
      { name: 'event', label: 'Event', type: 'select', options: [], source: 'event', help: 'If it was spent on an event, it counts towards what that event cost.' },
      { name: 'description', label: 'Description', type: 'textarea', wide: true },
      { name: 'receipts', label: 'Receipts', type: 'uploads', folder: 'receipts', wide: true },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
      { name: 'office', label: 'Office', type: 'select', options: [], source: 'office', narrowBy: 'country', help: 'Narrows to the chosen country.' },
      { name: 'created_by_name', label: 'Entered by', type: 'readonly' },
    ],
  },
  {
    key: 'invoices',
    label: 'Invoices',
    singular: 'invoice',
    // Filed with the finance pages rather than beside them: an invoice is read
    // next to the expenses that settle it, and the sidebar folds a resource and
    // a board category of the same name into one group.
    group: 'Giving',
    parent: 'Finance',
    icon: 'FileText',
    description:
      'Bills the Foundation has received, and whether they have been settled. An expense is money that has already gone out; an unpaid invoice has no expense to read, so without this there is nowhere to see what is owed or what is late.',
    titleField: 'supplier',
    searchHint: 'supplier, number, what it is for',
    columns: [
      { name: 'supplier', label: 'Supplier' },
      { name: 'number', label: 'Invoice no.' },
      { name: 'due_on', label: 'Due', date: true },
      { name: 'currency', label: 'Cur.' },
      { name: 'amount', label: 'Amount', numeric: true },
      { name: 'standing', label: 'Standing', badge: true },
      { name: 'status_display', label: 'Status', badge: true },
    ],
    filters: [
      // The two readings anybody opens this screen for, first.
      {
        name: 'settled', label: 'Settled', type: 'select',
        options: [
          { value: 'false', label: 'Outstanding' },
          { value: 'true', label: 'Paid' },
        ],
      },
      {
        name: 'overdue', label: 'Overdue', type: 'select',
        options: [
          { value: 'true', label: 'Past its due date' },
          { value: 'false', label: 'Not yet due' },
        ],
      },
      { name: 'status', label: 'Status', type: 'select', options: INVOICE_STATUS_OPTIONS },
      { name: 'currency', label: 'Currency', type: 'select', options: CURRENCY_OPTIONS, source: 'currency' },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
    ],
    fields: [
      { name: 'supplier', label: 'Supplier', type: 'text', required: true, help: 'Who billed us.' },
      { name: 'number', label: 'Invoice number', type: 'text', help: "The supplier's own number, as printed on it." },
      { name: 'description', label: 'What it is for', type: 'text', wide: true },
      { name: 'issued_on', label: 'Date on the invoice', type: 'date', required: true },
      { name: 'due_on', label: 'Due by', type: 'date', help: 'What makes an invoice show as late.' },
      { name: 'amount', label: 'Amount', type: 'number', required: true },
      { name: 'currency', label: 'Currency', type: 'select', options: CURRENCY_OPTIONS, source: 'currency' },
      { name: 'status', label: 'Status', type: 'select', options: INVOICE_STATUS_OPTIONS, help: 'There is no "paid" here: an invoice counts as paid once it carries a payment date or the expense that settled it.' },
      { name: 'paid_on', label: 'Paid on', type: 'date', help: 'Leave empty while it is still owed.' },
      {
        name: 'expense', label: 'Settled by this expense', type: 'select', options: [], source: 'expense',
        wide: true,
        help: 'The expense the payment was recorded as. Linking it marks the invoice paid.',
      },
      // Worked out from the dates rather than typed, so they are read here and
      // never offered on the form.
      { name: 'standing', label: 'Standing', type: 'readonly' },
      { name: 'outstanding', label: 'Still owed', type: 'readonly' },
      { name: 'document', label: 'The invoice itself', type: 'upload', folder: 'invoices', wide: true },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
      { name: 'office', label: 'Office', type: 'select', options: [], source: 'office', narrowBy: 'country', help: 'Narrows to the chosen country.' },
      { name: 'notes', label: 'Notes', type: 'textarea', wide: true },
    ],
  },
  {
    key: 'salaries',
    parent: 'People & HR',
    label: 'Salaries',
    singular: 'payment',
    group: 'Operations',
    icon: 'Wallet',
    description:
      'What each colleague was paid, for a period. A row per period rather than a figure on the person: pay changes, and a record overwritten each month cannot answer what was paid in March. Visible to the Executive and Finance only.',
    titleField: 'person_name',
    searchHint: 'name, period, reference',
    columns: [
      { name: 'person_name', label: 'Person' },
      { name: 'period', label: 'Covers' },
      { name: 'amount', label: 'Salary', numeric: true },
      { name: 'total', label: 'Total', numeric: true },
      { name: 'paid_on', label: 'Paid', date: true },
      { name: 'status_display', label: 'Status', badge: true },
    ],
    filters: [
      { name: 'person', label: 'Person', type: 'select', options: [], source: 'team' },
      { name: 'status', label: 'Status', type: 'select', options: SALARY_STATUS_OPTIONS },
    ],
    fields: [
      {
        name: 'person', label: 'Person', type: 'select', options: [], source: 'team',
        required: true, wide: true,
      },
      { name: 'period', label: 'What it covers', type: 'text', required: true, help: 'e.g. July 2026.' },
      { name: 'amount', label: 'Salary', type: 'number', required: true },
      { name: 'bonus', label: 'Bonus', type: 'number', help: 'Left empty when there is none.' },
      { name: 'currency', label: 'Currency', type: 'select', options: CURRENCY_OPTIONS, source: 'currency' },
      { name: 'status', label: 'Status', type: 'select', options: SALARY_STATUS_OPTIONS },
      { name: 'paid_on', label: 'Paid on', type: 'date' },
      { name: 'reference', label: 'Reference', type: 'text', wide: true, help: 'Bank or mobile money reference.' },
    ],
  },
  {
    key: 'exchange-rates',
    label: 'Exchange rates',
    singular: 'rate',
    group: 'Operations',
    parent: 'Compliance & offices',
    icon: 'ArrowLeftRight',
    description:
      'The rates used to state the accounting figures in one currency. Entered rather than fetched: a figure converted at a rate nobody recorded cannot be checked a year later.',
    titleField: 'summary',
    searchHint: 'currency, note',
    columns: [
      { name: 'base', label: 'From' },
      { name: 'quote', label: 'To' },
      { name: 'rate', label: 'Rate', numeric: true },
      { name: 'effective_from', label: 'From', date: true },
      { name: 'note', label: 'Source' },
    ],
    fields: [
      { name: 'base', label: 'From currency', type: 'text', required: true, help: 'e.g. UGX.' },
      { name: 'quote', label: 'To currency', type: 'text', required: true, help: 'e.g. USD.' },
      {
        name: 'rate', label: 'Rate', type: 'number', required: true, wide: true,
        help: 'One unit of the from-currency, in the to-currency.',
      },
      {
        name: 'effective_from', label: 'Applies from', type: 'date', required: true,
        help: 'Money dated on or after this uses it.',
      },
      {
        name: 'note', label: 'Where it came from', type: 'text', wide: true,
        help: 'e.g. Bank of Uganda mid-rate. So the figure can be checked later.',
      },
    ],
  },
  {
    key: 'offices',
    related: [
      { resource: 'scholarships', by: 'office', label: 'Bursaries run from here' },
      { resource: 'documents', by: 'office', label: 'Documents' },
    ],
    label: 'Offices',
    singular: 'office',
    group: 'Operations',
    parent: 'Compliance & offices',
    icon: 'Building2',
    description: 'Where the Foundation works from. One main office per country, plus any others.',
    titleField: 'name',
    searchHint: 'name, city, email',
    columns: [
      { name: 'name', label: 'Office' },
      { name: 'country_name', label: 'Country' },
      { name: 'city', label: 'City' },
      { name: 'is_main', label: 'Main' },
      { name: 'lead_name', label: 'Lead' },
      { name: 'staff_headcount', label: 'Staff', numeric: true },
      { name: 'is_active', label: 'Active' },
    ],
    filters: [{ name: 'country', label: 'Country', type: 'select', options: [], source: 'countryId' }],
    fields: [
      { name: 'name', label: 'Office name', type: 'text', required: true },
      { name: 'country', label: 'Country', type: 'select', options: [], source: 'countryId', required: true },
      { name: 'is_main', label: 'Main office for this country', type: 'boolean', help: 'Only one per country.' },
      { name: 'city', label: 'City / town', type: 'text' },
      { name: 'region', label: 'Region', type: 'text' },
      { name: 'address', label: 'Address', type: 'textarea', wide: true },
      { name: 'phone', label: 'Phone', type: 'tel' },
      { name: 'email', label: 'Email', type: 'email' },
      { name: 'order', label: 'Order', type: 'number' },
      { name: 'lead', label: 'Office lead', type: 'select', options: [], source: 'staff', help: 'Who runs this office.' },
      { name: 'registration_number', label: 'Registration number', type: 'text', help: 'As registered with the authorities in this country.' },
      { name: 'staff_headcount', label: 'Staff based here', type: 'number' },
      { name: 'established_on', label: 'Established', type: 'date' },
      { name: 'is_active', label: 'Active', type: 'boolean', default: true },
      { name: 'notes', label: 'Notes', type: 'textarea', wide: true },
    ],
  },
  {
    key: 'activity',
    unlisted: true,
    plural: 'entries',
    label: 'Activity log',
    singular: 'entry',
    group: 'Access',
    icon: 'ScrollText',
    description:
      'Who did what, and when. Written as things happen and never edited — there is no way to change an entry from in here.',
    titleField: 'summary',
    searchHint: 'person, record, detail',
    // Append-only: the API exposes no write routes, and the policy grants only
    // view. These flags keep the interface honest about that — no create, and
    // a detail page that reads as a record rather than a disabled form.
    noCreate: true,
    readOnly: true,
    columns: [
      { name: 'created_at', label: 'When', date: true },
      { name: 'actor_name', label: 'Who' },
      { name: 'action_display', label: 'Did what', badge: true },
      { name: 'object_label', label: 'To which record' },
      { name: 'change_summary', label: 'What changed' },
    ],
    filters: [
      {
        name: 'action', label: 'Action', type: 'select',
        options: [
          { value: 'create', label: 'Created' },
          { value: 'update', label: 'Updated' },
          { value: 'delete', label: 'Deleted' },
          { value: 'send', label: 'Sent' },
          { value: 'access_change', label: 'Changed access' },
          { value: 'upload', label: 'Uploaded a file' },
          { value: 'login', label: 'Signed in' },
          { value: 'login_failed', label: 'Failed sign-in' },
          { value: 'logout', label: 'Signed out' },
        ],
      },
      { name: 'resource', label: 'Area', type: 'text' },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
    ],
    fields: [
      { name: 'created_at', label: 'When', type: 'text' },
      { name: 'actor_name', label: 'Who', type: 'text' },
      { name: 'action_display', label: 'Action', type: 'text' },
      { name: 'resource', label: 'Area', type: 'text' },
      { name: 'object_label', label: 'Record', type: 'text', wide: true },
      { name: 'change_summary', label: 'What changed', type: 'textarea', wide: true },
      { name: 'detail', label: 'Detail', type: 'textarea', wide: true },
      { name: 'ip_address', label: 'IP address', type: 'text' },
      { name: 'user_agent', label: 'Browser', type: 'text', wide: true },
    ],
  },
  {
    key: 'users',
    label: 'Staff access',
    singular: 'account',
    group: 'Access',
    icon: 'ShieldCheck',
    description:
      'Who can sign in and what they can open. Open an account to change its role or country, set a new password, sign it out everywhere or revoke access.',
    titleField: 'username',
    searchHint: 'username, email, name',
    columns: [
      // An access row leads to the person, not to a username.
      { name: 'team_member_name', label: 'Colleague' },
      { name: 'email', label: 'Email' },
      { name: 'role_display', label: 'Role', badge: true },
      { name: 'country_label', label: 'Sees' },
      { name: 'last_login', label: 'Last signed in', date: true },
      { name: 'is_active', label: 'Active' },
    ],
    fields: [
      { name: 'username', label: 'Username', type: 'text', required: true },
      { name: 'email', label: 'Email', type: 'email' },
      { name: 'first_name', label: 'First name', type: 'text' },
      { name: 'last_name', label: 'Last name', type: 'text' },
      { name: 'is_staff', label: 'Dashboard access', type: 'boolean' },
      { name: 'is_active', label: 'Active', type: 'boolean', default: true },
      { name: 'is_superuser', label: 'Superuser', type: 'boolean' },
    ],
  },
  {
    key: 'schools',
    related: [
      { resource: 'scholarships', by: 'school', label: 'Students on bursary here' },
      // Who has left or joined matters as much as who is here now: a school a
      // student moved away from still taught them, and was paid for it.
      {
        resource: 'scholarship-transfers', by: 'to_school', label: 'Students who transferred in',
        columns: ['thumbnail', 'student_name', 'from_school_name', 'transferred_on'],
      },
      {
        resource: 'scholarship-transfers', by: 'from_school', label: 'Students who transferred out',
        columns: ['thumbnail', 'student_name', 'to_school_name', 'transferred_on'],
      },
      { resource: 'projects', by: 'school', label: 'Science Fair projects' },
      { resource: 'school-payment-details', by: 'school', label: 'Where money is sent' },
    ],
    label: 'Schools',
    singular: 'school',
    group: 'Programmes',
    icon: 'School',
    description:
      'Every school the Foundation works with, held once. Bursaries, Science Fair projects and mentees point at these records instead of each repeating the name, so a school can be counted across programmes.',
    titleField: 'name',
    searchHint: 'name, district, region, phone',
    columns: [
      { name: 'name', label: 'School' },
      { name: 'level_display', label: 'Level', badge: true },
      { name: 'district', label: 'District' },
      { name: 'country_display', label: 'Country' },
      { name: 'scholarship_count', label: 'Bursaries', numeric: true },
      { name: 'project_count', label: 'Projects', numeric: true },
      { name: 'status_display', label: 'Status', badge: true },
    ],
    filters: [
      { name: 'level', label: 'Level', type: 'select', options: SCHOOL_LEVEL_OPTIONS },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
      { name: 'region', label: 'Region', type: 'select', options: SCHOOL_REGION_FILTER },
      { name: 'status', label: 'Status', type: 'select', options: SCHOOL_STATUS_OPTIONS },
    ],
    fields: [
      { name: 'name', label: 'School name', type: 'text', required: true, wide: true },
      { name: 'level', label: 'Level', type: 'select', options: SCHOOL_LEVEL_OPTIONS, help: 'Decides which classes a student here can be in. In Kenya, junior school (Grades 7 to 9) is offered at both primary and secondary.' },
      { name: 'status', label: 'Status', type: 'select', options: SCHOOL_STATUS_OPTIONS },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
      { name: 'region', label: 'Region', type: 'select', options: SCHOOL_REGION_OPTIONS, narrowBy: 'country', help: 'Narrows to the chosen country.' },
      { name: 'district', label: 'District or county', type: 'text' },
      {
        name: 'phone', label: 'School phone', type: 'tel',
        help: "The school's number. A head teacher moves on and the number stays.",
      },
      {
        name: 'partnership_started_on', label: 'Partnership started', type: 'date',
        help: 'When the Foundation began working with this school.',
      },
    ],
  },
  {
    key: 'school-payment-details',
    label: 'School payment details',
    singular: 'payment route',
    group: 'Programmes',
    // Filed under Scholarships: it is consulted when fees are being sent, not
    // when a school is being set up.
    parent: 'Scholarships',
    icon: 'Landmark',
    description:
      'Where money for a school is actually sent. One record per route, because a school often has a bank account and a School Pay code at the same time — which fields matter depends on the method.',
    titleField: 'school_name',
    searchHint: 'school, code, bank, account number',
    columns: [
      { name: 'school_name', label: 'School' },
      { name: 'method_display', label: 'Method', badge: true },
      { name: 'payment_code', label: 'Payment code' },
      { name: 'bank_account_number', label: 'Account number' },
      { name: 'bursar_phone', label: 'Phone' },
      { name: 'is_primary', label: 'Default' },
    ],
    filters: [
      { name: 'school', label: 'School', type: 'select', options: [], source: 'school' },
      { name: 'method', label: 'Method', type: 'select', options: SCHOOL_PAYMENT_METHOD_OPTIONS },
    ],
    fields: [
      { name: 'school', label: 'School', type: 'select', options: [], source: 'school', required: true, wide: true },
      {
        name: 'method', label: 'Method', type: 'select', options: SCHOOL_PAYMENT_METHOD_OPTIONS,
        required: true, help: 'Which fields below apply depends on this.',
      },
      {
        name: 'payment_code', label: 'Payment code', type: 'text',
        help: "The school's own code, or its Paybill number. A pupil's individual code belongs on their bursary.",
      },
      { name: 'bank_name', label: 'Bank', type: 'text' },
      {
        name: 'bank_account_name', label: 'Account name', type: 'text', wide: true,
        help: 'Exactly as the bank holds it, or a transfer bounces.',
      },
      { name: 'bank_account_number', label: 'Account number', type: 'text' },
      {
        name: 'bursar_name', label: 'Bursar', type: 'text',
        help: 'Who to ask for about fees on this route.',
      },
      { name: 'bursar_phone', label: 'Bursar phone', type: 'tel' },
      {
        name: 'is_primary', label: 'Use this route by default', type: 'boolean',
        help: 'Where the money goes unless someone says otherwise.',
      },
      { name: 'is_active', label: 'Still in use', type: 'boolean' },
    ],
  },
  {
    key: 'students',
    related: [
      {
        resource: 'scholarships', by: 'student', label: 'Bursaries',
        columns: ['level_display', 'school_name', 'status_display'],
      },
      {
        resource: 'scholarship-payments', by: 'scholarship__student', label: 'Payments, all levels',
        columns: ['school_name', 'amount', 'paid_on'], noNew: true,
      },
      {
        resource: 'scholarship-transfers', by: 'scholarship__student', label: 'School transfers',
        columns: ['from_school_name', 'to_school_name', 'transferred_on'], noNew: true,
      },
    ],
    label: 'Students',
    singular: 'student',
    group: 'Programmes',
    parent: 'Scholarships',
    icon: 'Contact',
    openAfterCreate: true,
    description:
      'Everyone the Foundation pays fees for, recorded once. A student supported through primary, secondary and university has one record here and a bursary for each level, each at its own school.',
    titleField: 'name',
    searchHint: 'name, reference, guardian, school',
    columns: [
      { name: 'thumbnail', label: '', thumb: true },
      { name: 'name', label: 'Student' },
      { name: 'levels', label: 'Supported through' },
      { name: 'bursary_count', label: 'Bursaries', numeric: true },
      { name: 'total_paid', label: 'Total paid', numeric: true },
      { name: 'country_display', label: 'Country' },
    ],
    filters: [
      { name: 'scholarships__level', label: 'Level', type: 'select', options: BURSARY_LEVEL_OPTIONS },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
    ],
    fields: [
      { name: 'name', label: 'Student name', type: 'text', required: true, wide: true },
      {
        name: 'photo', label: 'Photograph', type: 'upload', folder: 'scholarships', wide: true,
        help: 'Uploads are served from a public address — see the note before adding a child\u2019s photograph.',
      },
      { name: 'reference', label: 'Reference', type: 'readonly', help: 'Issued by the system when the student is added.' },
      {
        name: 'scholarship_history', label: 'Scholarship history', type: 'readonly', wide: true,
        help: 'Every bursary this student has had, oldest first. Built from their bursaries.',
      },
      { name: 'total_paid', label: 'Total paid, all levels', type: 'readonly' },
      {
        name: 'gender', label: 'Gender', type: 'select',
        options: [
          { value: '', label: 'Not recorded' },
          { value: 'female', label: 'Female' },
          { value: 'male', label: 'Male' },
          { value: 'other', label: 'Prefer not to say' },
        ],
      },
      { name: 'date_of_birth', label: 'Date of birth', type: 'date' },
      { name: 'phone', label: 'Student phone', type: 'tel' },
      {
        name: 'country', label: 'Home country', type: 'select', options: COUNTRY_OPTIONS, source: 'country',
        help: 'Where the student is from. Left empty, it is taken from their first school.',
      },

      { name: 'guardian_name', label: 'Parent or guardian', type: 'text', wide: true },
      { name: 'guardian_relationship', label: 'Relationship', type: 'text', help: 'Mother, father, aunt, grandparent…' },
      { name: 'guardian_phone', label: 'Guardian phone', type: 'tel' },
      { name: 'guardian_address', label: 'Guardian address', type: 'text', wide: true },
      { name: 'notes', label: 'Notes', type: 'textarea', wide: true },
    ],
  },
  {
    key: 'scholarships',
    related: [
      {
        resource: 'students', by: 'scholarships', label: 'Student',
        columns: ['name', 'levels', 'total_paid'], noNew: true,
      },
      {
        resource: 'scholarships', by: 'student', idFrom: 'student', label: 'All bursaries for this student',
        columns: ['level_display', 'school_name', 'status_display'],
      },
      {
        resource: 'scholarship-terms', by: 'scholarship', label: 'Terms and fees due',
        columns: ['label', 'starts_on', 'outstanding'],
      },
      {
        resource: 'scholarship-payments', by: 'scholarship', label: 'Payments to the school',
        columns: ['term_label', 'amount', 'paid_on'],
      },
      {
        resource: 'scholarship-transfers', by: 'scholarship', label: 'School transfers',
        columns: ['from_school_name', 'to_school_name', 'transferred_on', 'class_on_arrival'],
      },
    ],
    plural: 'bursaries',
    label: 'Bursaries',
    singular: 'bursary',
    group: 'Programmes',
    parent: 'Scholarships',
    icon: 'GraduationCap',
    description:
      'One award to one student, for one level of education: which school, what it covers, and how long it runs. A student going on to the next level gets a new bursary under the same student. The money actually sent to each school is recorded against it as payments.',
    titleField: 'student_name',
    searchHint: 'student, school, guardian, reference',
    columns: [
      { name: 'thumbnail', label: '', thumb: true },
      { name: 'student_name', label: 'Student' },
      { name: 'level_display', label: 'Level', badge: true },
      { name: 'school_name', label: 'School' },
      { name: 'outstanding', label: 'Outstanding', numeric: true },
      { name: 'next_term_due', label: 'Next term due' },
      { name: 'status_display', label: 'Status', badge: true },
    ],
    filters: [
      {
        name: 'status', label: 'Status', type: 'select',
        options: [
          { value: 'pending', label: 'Pending start' },
          { value: 'active', label: 'Active' },
          { value: 'suspended', label: 'Suspended' },
          { value: 'completed', label: 'Completed' },
          { value: 'terminated', label: 'Terminated' },
        ],
      },
      { name: 'level', label: 'Level', type: 'select', options: BURSARY_LEVEL_OPTIONS },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
      { name: 'office', label: 'Office', type: 'select', options: [], source: 'office' },
    ],
    fields: [
      {
        name: 'student', label: 'Student', type: 'select', options: [], source: 'student',
        required: true, wide: true,
        help: 'Not in the list? Add them under Students first. A student going on to the next level keeps the same record and gets a new bursary.',
      },
      { name: 'reference', label: 'Reference', type: 'readonly', help: 'Issued by the system when the bursary is created.' },
      {
        name: 'school', label: 'School', type: 'select', options: [], source: 'school',
        required: true, wide: true,
        help: 'The school they are at now. To move a student to another school, record a school transfer instead of changing this — that keeps the old school in their record. Change it here only to correct a mistake on a new bursary.',
      },
      {
        name: 'level', label: 'Level', type: 'select', options: BURSARY_LEVEL_OPTIONS,
        help: 'What this bursary pays for. Left empty, it is taken from the school. A school that teaches both primary and secondary needs it chosen.',
      },
      {
        name: 'schools_attended', label: 'Schools attended', type: 'readonly', wide: true,
        help: 'Every school this student has been at on the bursary, oldest first. Built from their school transfers.',
      },
      {
        name: 'school_pay_code', label: 'School Pay code or account number', type: 'text', wide: true,
        help: "This student's own School Pay code, or the account number to quote on a Kenyan Paybill. The school's general code, if it has one, lives on its payment route.",
      },
      {
        name: 'class_at_award', label: 'Class when the bursary started', type: 'select',
        options: [], source: 'schoolClass', narrowBy: 'school',
        help: 'Never changes. It is what makes progress answerable years later.',
      },
      {
        name: 'current_class', label: 'Class now', type: 'select',
        options: [], source: 'schoolClass', narrowBy: 'school',
        help: 'The classes this school teaches. Move it up as the student does.',
      },
      // What they are actually studying. The class alone does not say it:
      // "Year 2" is not an education, and neither is "S5".
      {
        name: 'course', label: 'Course', type: 'text', wide: true,
        help: 'For a student at a university or technical institute — the programme they are on.',
      },
      {
        name: 'combination', label: 'Combination or pathway', type: 'text',
        help: 'For S5 and S6, the A-level subjects, e.g. PCM or HEG. For Kenyan Grades 10 to 12, the pathway: STEM, Social Sciences, or Arts and Sports Science.',
      },


      { name: 'amount_per_term', label: 'Amount per term', type: 'number' },
      { name: 'total_committed', label: 'Total committed', type: 'number', help: 'If a whole figure was agreed up front.' },
      { name: 'currency', label: 'Currency', type: 'select', options: CURRENCY_OPTIONS, source: 'currency', help: 'Left empty on a new bursary, the currency of the school\u2019s country is used.' },
      { name: 'started_on', label: 'Started', type: 'date' },
      { name: 'expected_end_on', label: 'Expected to finish', type: 'date', help: 'How long the bursary is expected to run.' },
      {
        name: 'status', label: 'Status', type: 'select', required: true,
        options: [
          { value: 'pending', label: 'Pending start' },
          { value: 'active', label: 'Active' },
          { value: 'suspended', label: 'Suspended' },
          { value: 'completed', label: 'Completed' },
          { value: 'terminated', label: 'Terminated' },
        ],
      },
      { name: 'ended_on', label: 'Ended', type: 'date', help: 'Required once the status is completed or terminated.' },
      {
        name: 'termination_reason', label: 'Why it ended', type: 'textarea', wide: true,
        help: 'Required when a bursary is terminated rather than completed.',
      },

      {
        name: 'benefits', label: 'What else the bursary covers', type: 'list', wide: true,
        addLabel: 'Add a benefit',
        itemFields: [
          { name: 'label', label: 'Benefit' },
          { name: 'detail', label: 'Detail' },
        ],
      },

      { name: 'office', label: 'Office', type: 'select', options: [], source: 'office', narrowBy: 'country', help: 'Narrows to the chosen country.' },
    ],
  },
  {
    key: 'scholarship-terms',
    detailsAt: { resource: 'scholarships', field: 'scholarship' },
    plural: 'terms',
    label: 'Terms and fees due',
    singular: 'term',
    group: 'Programmes',
    parent: 'Scholarships',
    icon: 'CalendarRange',
    description:
      'When each term runs and what it costs. Fees fall due term by term, so this is what makes "is anything owed right now" answerable — outstanding is the term\'s fees less the payments recorded against it.',
    titleField: 'label',
    searchHint: 'term, year, student',
    columns: [
      { name: 'thumbnail', label: '', thumb: true },
      { name: 'student_name', label: 'Student' },
      { name: 'label', label: 'Term' },
      { name: 'starts_on', label: 'Begins', date: true },
      { name: 'amount_due_effective', label: 'Fees due', numeric: true },
      { name: 'outstanding', label: 'Outstanding', numeric: true },
    ],
    filters: [
      { name: 'scholarship', label: 'Bursary', type: 'select', options: [], source: 'scholarship' },
    ],
    fields: [
      {
        name: 'scholarship', label: 'Bursary', type: 'select', options: [], source: 'scholarship',
        required: true, wide: true,
      },
      {
        name: 'label', label: 'Term', type: 'select', options: [], source: 'period',
        narrowBy: 'scholarship', required: true,
        help: 'The periods this student\u2019s school runs — three terms, or two semesters at a university.',
      },
      { name: 'academic_year', label: 'Academic year', type: 'text', help: 'e.g. 2026.' },
      {
        name: 'starts_on', label: 'Term begins', type: 'date',
        help: 'Left empty until the school publishes its calendar. Fee reminders need it.',
      },
      { name: 'ends_on', label: 'Term ends', type: 'date' },
      {
        name: 'amount_due', label: 'Fees due this term', type: 'number', wide: true,
        help: "Leave empty to use the bursary's amount per term.",
      },
    ],
  },
  {
    key: 'scholarship-payments',
    plural: 'payments',
    label: 'Payments to schools',
    singular: 'payment',
    group: 'Programmes',
    parent: 'Scholarships',
    icon: 'Receipt',
    description:
      'Every transfer made to a school under a bursary, with its receipts. Kept as separate rows rather than a running total, so what was paid in a given term stays answerable.',
    titleField: 'term_label',
    searchHint: 'student, school, term, reference',
    columns: [
      // Who it was for, then what was paid, then the proof.
      { name: 'thumbnail', label: '', thumb: true },
      { name: 'student_name', label: 'Student' },
      { name: 'level_display', label: 'Level' },
      { name: 'school_name', label: 'School' },
      { name: 'term_label', label: 'Covers' },
      { name: 'amount', label: 'Amount', numeric: true },
      { name: 'currency', label: 'Currency' },
      { name: 'paid_on', label: 'Paid', date: true },
      { name: 'receipts', label: 'Receipt', thumb: true },
    ],
    filters: [
      { name: 'scholarship__level', label: 'Level', type: 'select', options: BURSARY_LEVEL_OPTIONS },
      { name: 'scholarship', label: 'Bursary', type: 'select', options: [], source: 'scholarship' },
      {
        name: 'method', label: 'Method', type: 'select',
        options: [
          { value: 'bank', label: 'Bank transfer' },
          { value: 'mobile', label: 'Mobile money' },
          { value: 'cheque', label: 'Cheque' },
          { value: 'cash', label: 'Cash' },
          { value: 'other', label: 'Other' },
        ],
      },
    ],
    fields: [
      { name: 'scholarship', label: 'Bursary', type: 'select', options: [], source: 'scholarship', required: true, wide: true },
      { name: 'paid_on', label: 'Date paid', type: 'date', required: true },
      { name: 'amount', label: 'Amount', type: 'number', required: true },
      { name: 'currency', label: 'Currency', type: 'select', options: CURRENCY_OPTIONS, source: 'currency', help: 'Left empty, the bursary\u2019s currency is used.' },
      {
        name: 'term', label: 'Term this settles', type: 'select', options: [], source: 'term',
        narrowBy: 'scholarship', wide: true,
        help: 'Only this student\u2019s terms, and the periods their school runs — three terms, or two semesters at a university. Choosing one marked "not set up yet" creates it against the year of this payment; its dates can be filled in later.',
      },
      {
        name: 'method', label: 'Method', type: 'select',
        options: [
          { value: 'bank', label: 'Bank transfer' },
          { value: 'mobile', label: 'Mobile money' },
          { value: 'cheque', label: 'Cheque' },
          { value: 'cash', label: 'Cash' },
          { value: 'other', label: 'Other' },
        ],
      },
      {
        name: 'paid_by', label: 'Paid by', type: 'select', options: [], source: 'staff',
        help: 'The colleague who actually sent it — not necessarily whoever types the record.',
      },
      { name: 'reference', label: 'Reference', type: 'text', help: 'Bank or mobile money reference.' },
      { name: 'paid_to', label: 'Paid to', type: 'text', wide: true, help: 'Only if it did not go to the school\u2019s usual account.' },
      {
        name: 'receipts', label: 'Receipts', type: 'uploads', folder: 'receipts', wide: true,
        help: 'The bank slip, the school\u2019s receipt, a stamped fee card — add as many as came back.',
      },
      { name: 'notes', label: 'Notes', type: 'textarea', wide: true },
      {
        name: 'school_name', label: 'Paid to school', type: 'readonly',
        help: 'The student\u2019s school when this was recorded. It stays the same if they later transfer.',
      },
      { name: 'recorded_by_name', label: 'Recorded by', type: 'readonly' },
    ],
  },
  {
    key: 'scholarship-transfers',
    plural: 'transfers',
    label: 'School transfers',
    singular: 'school transfer',
    group: 'Programmes',
    parent: 'Scholarships',
    icon: 'ArrowRightLeft',
    description:
      'Students who changed school within one level. Going on to the next level is a new bursary instead. Recording a transfer moves the bursary to the new school and keeps the old one in the student\u2019s record, so every school they have attended can be read back in order. Payments already made stay against the school they were paid to.',
    titleField: 'student_name',
    searchHint: 'student, reference, school, reason',
    columns: [
      { name: 'thumbnail', label: '', thumb: true },
      { name: 'student_name', label: 'Student' },
      { name: 'from_school_name', label: 'From' },
      { name: 'to_school_name', label: 'To' },
      { name: 'transferred_on', label: 'Moved', date: true },
      { name: 'class_on_arrival', label: 'Joined in' },
    ],
    filters: [
      { name: 'scholarship', label: 'Bursary', type: 'select', options: [], source: 'scholarship' },
      { name: 'from_school', label: 'From school', type: 'select', options: [], source: 'school' },
      { name: 'to_school', label: 'To school', type: 'select', options: [], source: 'school' },
    ],
    fields: [
      {
        name: 'scholarship', label: 'Student', type: 'select', options: [], source: 'scholarship',
        required: true, wide: true, lockedAfterCreate: true,
      },
      {
        name: 'from_school_name', label: 'Moving from', type: 'readonly', wide: true,
        help: 'Taken from the bursary: the school they are on record at now.',
      },
      {
        name: 'to_school', label: 'New school', type: 'select', options: [], source: 'school',
        required: true, wide: true,
        help: 'Not in the list? Add it under Schools first.',
      },
      {
        name: 'transferred_on', label: 'Date of transfer', type: 'date', required: true,
        help: 'When they started at the new school.',
      },
      {
        name: 'class_on_arrival', label: 'Class at the new school', type: 'text',
        help: 'e.g. S3, or Grade 8 in Kenya. Becomes the bursary\u2019s current class.',
      },
      {
        name: 'new_school_pay_code', label: 'New School Pay code', type: 'text', wide: true,
        help: 'Their code at the new school. The old code is kept on this transfer, since the old school issued it.',
      },
      {
        name: 'new_currency', label: 'New currency', type: 'select', options: CURRENCY_OPTIONS, source: 'currency',
        help: 'Only if the new school charges in a different currency, such as a move to Kenya. Terms and payments before the move keep the old one.',
      },
      {
        name: 'new_amount_per_term', label: 'New amount per term', type: 'number',
        help: 'Only if the bursary now covers a different amount. Needed when the currency changes.',
      },
      { name: 'fees_before', label: 'Fees before the move', type: 'readonly', wide: true },
      {
        name: 'reason', label: 'Why they moved', type: 'textarea', wide: true,
        help: 'Family relocated, fees, performance, a place at another school…',
      },
      {
        name: 'documents', label: 'Documents', type: 'uploads', folder: 'transfers', wide: true,
        help: 'Transfer letter, admission letter, last report card.',
      },
      { name: 'recorded_by_name', label: 'Recorded by', type: 'readonly' },
    ],
  },
  {
    key: 'events',
    label: 'Events',
    singular: 'event',
    group: 'Programmes',
    parent: EVENTS_GROUP,
    icon: 'CalendarRange',
    description:
      'Mentorship sessions, fairs, visits and anything else the Foundation puts on, followed from the first idea to the closing note.',
    titleField: 'name',
    searchHint: 'name, theme, venue',
    openAfterCreate: true,
    returnTo: { resource: 'events', field: 'id' },
    columns: [
      { name: 'name', label: 'Event' },
      { name: 'kind_display', label: 'Kind' },
      { name: 'stage_display', label: 'Stage', badge: true },
      { name: 'starts_on', label: 'Date', date: true },
      { name: 'venue', label: 'Venue' },
      { name: 'checklist', label: 'Checklist' },
      { name: 'attended', label: 'Attended', numeric: true },
    ],
    filters: [
      {
        name: 'when', label: 'Dates', type: 'select',
        options: [
          { value: 'upcoming', label: 'Coming up' },
          { value: 'past', label: 'Past' },
          { value: 'undated', label: 'No date yet' },
        ],
      },
      { name: 'stage', label: 'Stages', type: 'select', options: EVENT_STAGE_OPTIONS },
      { name: 'kind', label: 'Kinds', type: 'select', options: EVENT_KIND_OPTIONS },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
    ],
    fields: [
      { name: 'name', label: 'Event', type: 'text', required: true, wide: true, help: 'A name is all an idea needs. The rest can follow.' },
      { name: 'kind', label: 'Kind', type: 'select', options: EVENT_KIND_OPTIONS, default: 'mentorship' },
      { name: 'stage', label: 'Stage', type: 'select', options: EVENT_STAGE_OPTIONS, default: 'idea' },
      { name: 'theme', label: 'Theme', type: 'text', wide: true },
      { name: 'aim', label: 'What it is for, and who', type: 'textarea', wide: true },
      { name: 'starts_on', label: 'Date', type: 'date' },
      { name: 'ends_on', label: 'Last day', type: 'date', help: 'Only if it runs over more than one day.' },
      { name: 'starts_at', label: 'Starts at', type: 'time' },
      { name: 'ends_at', label: 'Ends at', type: 'time' },
      { name: 'venue', label: 'Venue', type: 'text' },
      { name: 'town', label: 'Town', type: 'text' },
      { name: 'country', label: 'Country', type: 'select', options: COUNTRY_OPTIONS, source: 'country' },
      { name: 'office', label: 'Office', type: 'select', options: [], source: 'office', narrowBy: 'country', help: 'Narrows to the chosen country.' },
      { name: 'lead', label: 'Who is running it', type: 'select', options: [], source: 'staff' },
      { name: 'cohort', label: 'Cohort', type: 'select', options: [], source: 'cohort' },
      { name: 'expected_people', label: 'People expected', type: 'number' },
      { name: 'budget', label: 'Budget', type: 'number' },
      { name: 'currency', label: 'Currency', type: 'select', options: CURRENCY_OPTIONS, source: 'currency', help: 'Left blank, it is the currency of the country.' },
      { name: 'notes', label: 'Notes', type: 'textarea', wide: true },
    ],
  },
  // The sheets of an event. Each is read and filled in on the event's own page,
  // so none has a row in the nav and opening one leads back to the event.
  {
    key: 'event-tasks',
    label: 'Checklist',
    singular: 'checklist item',
    group: 'Programmes',
    unlisted: true,
    detailsAt: { resource: 'events', field: 'event' },
    returnTo: { resource: 'events', field: 'event', tab: 'checklist' },
    icon: 'CalendarRange',
    titleField: 'title',
    columns: [
      { name: 'title', label: 'What' },
      { name: 'event_name', label: 'Event' },
      { name: 'phase_display', label: 'When', badge: true },
      { name: 'due', label: 'Due', date: true },
      { name: 'owner_name', label: 'Who' },
      { name: 'is_done', label: 'Done' },
    ],
    filters: [
      { name: 'event', label: 'Events', type: 'select', options: [], source: 'event' },
      { name: 'phase', label: 'Phases', type: 'select', options: TASK_PHASE_OPTIONS },
    ],
    fields: [
      { name: 'event', label: 'Event', type: 'select', options: [], source: 'event', required: true, wide: true },
      { name: 'title', label: 'What', type: 'text', required: true, wide: true },
      { name: 'phase', label: 'When', type: 'select', options: TASK_PHASE_OPTIONS },
      { name: 'owner', label: 'Who', type: 'select', options: [], source: 'staff' },
      { name: 'days_from_event', label: 'Days from the event', type: 'number', help: '-14 is two weeks before, 3 is three days after. It moves when the event moves.' },
      { name: 'due_on', label: 'Or a fixed date', type: 'date' },
      { name: 'is_done', label: 'Done', type: 'boolean' },
      { name: 'notes', label: 'Notes', type: 'textarea', wide: true },
    ],
  },
  {
    key: 'event-sessions',
    label: 'Programme',
    singular: 'programme item',
    group: 'Programmes',
    unlisted: true,
    detailsAt: { resource: 'events', field: 'event' },
    returnTo: { resource: 'events', field: 'event', tab: 'programme' },
    icon: 'CalendarRange',
    titleField: 'title',
    columns: [
      { name: 'title', label: 'What' },
      { name: 'event_name', label: 'Event' },
      { name: 'starts_at', label: 'From' },
      { name: 'speaker', label: 'Led by' },
      { name: 'status_display', label: 'How it went', badge: true },
    ],
    filters: [{ name: 'event', label: 'Events', type: 'select', options: [], source: 'event' }],
    fields: [
      { name: 'event', label: 'Event', type: 'select', options: [], source: 'event', required: true, wide: true },
      { name: 'title', label: 'What', type: 'text', required: true, wide: true },
      { name: 'starts_at', label: 'From', type: 'time' },
      { name: 'ends_at', label: 'To', type: 'time' },
      { name: 'day', label: 'Day', type: 'date', help: 'Only for an event of several days.' },
      { name: 'speaker', label: 'Led by', type: 'text' },
      { name: 'status', label: 'How it went', type: 'select', options: SESSION_STATUS_OPTIONS },
      { name: 'note', label: 'What changed', type: 'text', wide: true },
    ],
  },
  {
    key: 'event-attendees',
    label: 'People',
    singular: 'person',
    plural: 'people',
    group: 'Programmes',
    unlisted: true,
    detailsAt: { resource: 'events', field: 'event' },
    returnTo: { resource: 'events', field: 'event', tab: 'people' },
    icon: 'Users',
    titleField: 'name',
    columns: [
      { name: 'name', label: 'Name' },
      { name: 'event_name', label: 'Event' },
      { name: 'role_display', label: 'As' },
      { name: 'came_from', label: 'School or organisation' },
      { name: 'status_display', label: 'Status', badge: true },
    ],
    filters: [
      { name: 'event', label: 'Events', type: 'select', options: [], source: 'event' },
      { name: 'role', label: 'Roles', type: 'select', options: EVENT_ROLE_OPTIONS },
      { name: 'status', label: 'Statuses', type: 'select', options: ATTENDANCE_OPTIONS },
    ],
    fields: [
      { name: 'event', label: 'Event', type: 'select', options: [], source: 'event', required: true, wide: true },
      { name: 'name', label: 'Name', type: 'text', required: true, wide: true },
      { name: 'role', label: 'As', type: 'select', options: EVENT_ROLE_OPTIONS },
      { name: 'status', label: 'Status', type: 'select', options: ATTENDANCE_OPTIONS },
      { name: 'school', label: 'School', type: 'select', options: [], source: 'school' },
      { name: 'organisation', label: 'Or organisation', type: 'text', help: 'If it is not one of the schools on record.' },
      { name: 'address', label: 'Address', type: 'text' },
      { name: 'phone', label: 'Phone', type: 'tel' },
      { name: 'time_in', label: 'Time in', type: 'time' },
      { name: 'signed', label: 'Signed the sheet', type: 'boolean' },
      { name: 'for_interview', label: 'Down to speak to the press', type: 'boolean' },
      { name: 'student', label: 'Bursary student', type: 'select', options: [], source: 'student', help: 'If they are on a bursary.' },
      { name: 'mentee', label: 'Mentee', type: 'select', options: [], source: 'mentee' },
      { name: 'mentor', label: 'Mentor', type: 'select', options: [], source: 'mentor' },
      { name: 'notes', label: 'Notes', type: 'textarea', wide: true },
    ],
  },
  {
    key: 'event-refunds',
    label: 'Transport refunds',
    singular: 'refund',
    group: 'Programmes',
    unlisted: true,
    detailsAt: { resource: 'events', field: 'event' },
    returnTo: { resource: 'events', field: 'event', tab: 'money' },
    icon: 'Receipt',
    titleField: 'name',
    columns: [
      { name: 'name', label: 'Paid to' },
      { name: 'event_name', label: 'Event' },
      { name: 'amount', label: 'Amount', numeric: true },
      { name: 'signed', label: 'Signed' },
    ],
    filters: [{ name: 'event', label: 'Events', type: 'select', options: [], source: 'event' }],
    fields: [
      { name: 'event', label: 'Event', type: 'select', options: [], source: 'event', required: true, wide: true },
      { name: 'attendee', label: 'On the attendance list', type: 'select', options: [], source: 'attendee', narrowBy: 'event' },
      { name: 'name', label: 'Paid to', type: 'text', help: 'Left blank, it is the name on the attendance list.' },
      { name: 'amount', label: 'Amount', type: 'number', required: true },
      { name: 'currency', label: 'Currency', type: 'select', options: CURRENCY_OPTIONS, source: 'currency' },
      { name: 'signed', label: 'Signed for it', type: 'boolean' },
      { name: 'notes', label: 'Notes', type: 'text', wide: true },
    ],
  },
  {
    key: 'event-feedback',
    label: 'Feedback',
    singular: 'feedback form',
    group: 'Programmes',
    unlisted: true,
    detailsAt: { resource: 'events', field: 'event' },
    returnTo: { resource: 'events', field: 'event', tab: 'feedback' },
    icon: 'FileText',
    titleField: 'event_name',
    columns: [
      { name: 'event_name', label: 'Event' },
      { name: 'role_display', label: 'From' },
      { name: 'overall', label: 'Overall', numeric: true },
      { name: 'come_again_display', label: 'Would come again', badge: true },
      { name: 'mentoring_display', label: 'Would like to' },
    ],
    filters: [
      { name: 'event', label: 'Events', type: 'select', options: [], source: 'event' },
      { name: 'mentoring', label: 'Wishes', type: 'select', options: MENTORING_OPTIONS },
    ],
    fields: [
      { name: 'event', label: 'Event', type: 'select', options: [], source: 'event', required: true, wide: true },
      { name: 'role', label: 'I am a', type: 'select', options: FEEDBACK_ROLE_OPTIONS },
      ...FEEDBACK_RATINGS.map((r) => ({
        name: r.name, label: r.label, type: 'number' as const,
        help: '1 is poor, 5 is excellent. Blank if they left it out.',
      })),
      { name: 'most_useful', label: 'Most useful thing learned', type: 'textarea', wide: true },
      { name: 'do_better', label: 'What to do better', type: 'textarea', wide: true },
      { name: 'problem_to_solve', label: 'Problem they would like to solve', type: 'textarea', wide: true },
      { name: 'come_again', label: 'Would come again', type: 'select', options: COME_AGAIN_OPTIONS },
      { name: 'mentoring', label: 'Would like to', type: 'select', options: MENTORING_OPTIONS },
      { name: 'contact_name', label: 'Name', type: 'text', help: 'Only if they wrote it on the form.' },
      { name: 'contact_details', label: 'Phone or email', type: 'text', help: 'Only if they wrote it on the form.' },
    ],
  },
];

export const RESOURCE_BY_KEY = Object.fromEntries(RESOURCES.map((r) => [r.key, r]));

/**
 * What to list beside a record: whatever the resource declares, and its own
 * history.
 *
 * The history needs no declaration — the log is one table keyed by resource
 * and id — but it does have to be added in the same place for every page, or
 * the bespoke detail pages quietly lack what the generic one has.
 */
export function relatedFor(key: string): Related[] {
  const declared = RESOURCE_BY_KEY[key]?.related ?? [];
  if (key === 'activity') return declared;
  return [
    ...declared,
    {
      resource: 'activity',
      by: 'object_id',
      extra: { resource: key },
      label: 'History',
      columns: ['created_at', 'action_display', 'actor_name'],
    },
  ];
}

type OptionSource = NonNullable<Field['source']>;

function optionsFor(
  source: OptionSource,
  options: {
    countries: { value: string; label: string }[];
    currencies: { value: string; label: string }[];
    countryIds?: { value: string; label: string }[];
    offices?: { value: string; label: string }[];
    documents?: { value: string; label: string }[];
    staff?: { value: string; label: string }[];
    projects?: { value: string; label: string }[];
    scholarships?: { value: string; label: string }[];
    students?: { value: string; label: string }[];
    schools?: { value: string; label: string }[];
    terms?: ({ value: string; label: string } & Record<string, unknown>)[];
    team?: { value: string; label: string }[];
    expenses?: { value: string; label: string }[];
    periods?: ({ value: string; label: string } & Record<string, unknown>)[];
    classes?: ({ value: string; label: string } & Record<string, unknown>)[];
    mentors?: { value: string; label: string }[];
    mentees?: { value: string; label: string }[];
    cohorts?: { value: string; label: string }[];
    events?: { value: string; label: string }[];
    attendees?: ({ value: string; label: string } & Record<string, unknown>)[];
    stories?: { value: string; label: string }[];
  }
) {
  if (source === 'currency') return options.currencies;
  // `countryId` picks a row in the countries table; `country` picks a code
  // stored on the record. They look alike and are not interchangeable.
  if (source === 'countryId') return options.countryIds ?? [];
  if (source === 'office') return options.offices ?? [];
  if (source === 'document') return options.documents ?? [];
  if (source === 'staff') return options.staff ?? [];
  if (source === 'project') return options.projects ?? [];
  if (source === 'scholarship') return options.scholarships ?? [];
  if (source === 'student') return options.students ?? [];
  if (source === 'school') return options.schools ?? [];
  if (source === 'term') return options.terms ?? [];
  if (source === 'team') return options.team ?? [];
  if (source === 'expense') return options.expenses ?? [];
  if (source === 'period') return options.periods ?? [];
  if (source === 'schoolClass') return options.classes ?? [];
  if (source === 'mentor') return options.mentors ?? [];
  if (source === 'mentee') return options.mentees ?? [];
  if (source === 'cohort') return options.cohorts ?? [];
  if (source === 'event') return options.events ?? [];
  if (source === 'attendee') return options.attendees ?? [];
  if (source === 'story') return options.stories ?? [];
  return options.countries;
}

/** Which option list (by its key in OptionLists) feeds each field source. */
const LIST_FOR_SOURCE: Record<OptionSource, string> = {
  country: 'countries',
  currency: 'currencies',
  countryId: 'countryIds',
  office: 'offices',
  document: 'documents',
  staff: 'staff',
  project: 'projects',
  scholarship: 'scholarships',
  student: 'students',
  school: 'schools',
  term: 'terms',
  team: 'team',
  expense: 'expenses',
  period: 'periods',
  schoolClass: 'classes',
  mentor: 'mentors',
  mentee: 'mentees',
  cohort: 'cohorts',
  event: 'events',
  attendee: 'attendees',
  story: 'stories',
};

/**
 * The option lists a page actually needs: the filters' for a list page, the
 * fields' for a record or a form. Asking for only these keeps a page from
 * downloading every school, bursary and staff account to draw one select.
 */
export function optionListsFor(resource: Resource, part: 'filters' | 'fields'): string[] {
  const used = (part === 'filters' ? resource.filters ?? [] : resource.fields)
    .map((f) => f.source)
    .filter((source): source is OptionSource => Boolean(source))
    .map((source) => LIST_FOR_SOURCE[source]);
  return [...new Set(used)];
}

/** Substitute the data-driven options into a resource's fields. */
export function withOptions(
  resource: Resource,
  options: {
    countries: { value: string; label: string }[];
    currencies: { value: string; label: string }[];
    countryIds?: { value: string; label: string }[];
    offices?: { value: string; label: string }[];
    documents?: { value: string; label: string }[];
    staff?: { value: string; label: string }[];
    projects?: { value: string; label: string }[];
    scholarships?: { value: string; label: string }[];
    students?: { value: string; label: string }[];
    schools?: { value: string; label: string }[];
    terms?: ({ value: string; label: string } & Record<string, unknown>)[];
    team?: { value: string; label: string }[];
    expenses?: { value: string; label: string }[];
    periods?: ({ value: string; label: string } & Record<string, unknown>)[];
    classes?: ({ value: string; label: string } & Record<string, unknown>)[];
    mentors?: { value: string; label: string }[];
    mentees?: { value: string; label: string }[];
    cohorts?: { value: string; label: string }[];
    events?: { value: string; label: string }[];
    attendees?: ({ value: string; label: string } & Record<string, unknown>)[];
    stories?: { value: string; label: string }[];
  }
): Resource {
  return {
    ...resource,
    fields: resource.fields.map((f) =>
      f.source ? { ...f, options: optionsFor(f.source, options) } : f
    ),
    filters: resource.filters?.map((f) =>
      f.source ? { ...f, options: optionsFor(f.source, options) } : f
    ),
  };
}

export const GROUP_ORDER: Resource['group'][] = [
  'Inbox',
  'Giving',
  'Programmes',
  'Website',
  'Operations',
  'Access',
];
