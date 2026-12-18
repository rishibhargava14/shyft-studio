/* Generated from Pydantic models by packages/schemas/gen.mjs. Do not edit. */

export type Value = string | null;
export type Confidence = number;
export type Source =
  "lookup" | "photo_extraction" | "answer" | "voice_note" | "inferred" | "owner_edit" | "chat_update";
export type Evidence = string | null;
export type UpdatedAt = string;
export type ConfirmedByOwner = boolean;
export type Category = "bakery_cafe" | "salon_spa" | "home_services" | "clinic" | "tutor_coaching" | "other";
export type Confidence1 = number;
export type Source1 =
  "lookup" | "photo_extraction" | "answer" | "voice_note" | "inferred" | "owner_edit" | "chat_update";
export type Evidence1 = string | null;
export type UpdatedAt1 = string;
export type ConfirmedByOwner1 = boolean;
export type Value1 = string[] | null;
export type Confidence2 = number;
export type Source2 =
  "lookup" | "photo_extraction" | "answer" | "voice_note" | "inferred" | "owner_edit" | "chat_update";
export type Evidence2 = string | null;
export type UpdatedAt2 = string;
export type ConfirmedByOwner2 = boolean;
export type Value2 = number | null;
export type Confidence3 = number;
export type Source3 =
  "lookup" | "photo_extraction" | "answer" | "voice_note" | "inferred" | "owner_edit" | "chat_update";
export type Evidence3 = string | null;
export type UpdatedAt3 = string;
export type ConfirmedByOwner3 = boolean;
export type Lat = number;
export type Lng = number;
export type Confidence4 = number;
export type Source4 =
  "lookup" | "photo_extraction" | "answer" | "voice_note" | "inferred" | "owner_edit" | "chat_update";
export type Evidence4 = string | null;
export type UpdatedAt4 = string;
export type ConfirmedByOwner4 = boolean;
export type Open = string;
export type Close = string;
export type Mon = TimeRange[];
export type Tue = TimeRange[];
export type Wed = TimeRange[];
export type Thu = TimeRange[];
export type Fri = TimeRange[];
export type Sat = TimeRange[];
export type Sun = TimeRange[];
export type Confidence5 = number;
export type Source5 =
  "lookup" | "photo_extraction" | "answer" | "voice_note" | "inferred" | "owner_edit" | "chat_update";
export type Evidence5 = string | null;
export type UpdatedAt5 = string;
export type ConfirmedByOwner5 = boolean;
export type Value3 = HoursException[] | null;
export type Id = string;
export type StartDate = string;
export type EndDate = string;
export type Closed = boolean;
export type Ranges = TimeRange[];
export type Reason = string | null;
export type AutoExpire = boolean;
export type Confidence6 = number;
export type Source6 =
  "lookup" | "photo_extraction" | "answer" | "voice_note" | "inferred" | "owner_edit" | "chat_update";
export type Evidence6 = string | null;
export type UpdatedAt6 = string;
export type ConfirmedByOwner6 = boolean;
export type Value4 = Offering[] | null;
export type Id1 = string;
export type Name = string;
export type Description = string | null;
export type Type = "exact" | "range" | "on_request";
export type Amount = number | null;
export type Min = number | null;
export type Max = number | null;
export type Currency = string;
export type Unit = string | null;
export type Category1 = string | null;
export type IsBestseller = boolean;
export type PhotoIds = string[];
export type Source7 =
  "lookup" | "photo_extraction" | "answer" | "voice_note" | "inferred" | "owner_edit" | "chat_update";
export type PriceConfirmedAt = string | null;
export type Confidence7 = number;
export type Source8 =
  "lookup" | "photo_extraction" | "answer" | "voice_note" | "inferred" | "owner_edit" | "chat_update";
export type Evidence7 = string | null;
export type UpdatedAt7 = string;
export type ConfirmedByOwner7 = boolean;
export type Goal = "calls" | "whatsapp_orders" | "bookings" | "walk_ins" | "enquiries_form";
export type Confidence8 = number;
export type Source9 =
  "lookup" | "photo_extraction" | "answer" | "voice_note" | "inferred" | "owner_edit" | "chat_update";
export type Evidence8 = string | null;
export type UpdatedAt8 = string;
export type ConfirmedByOwner8 = boolean;
export type Value5 = Reason1[] | null;
export type Id2 = string;
export type Text = string;
export type Source10 =
  "lookup" | "photo_extraction" | "answer" | "voice_note" | "inferred" | "owner_edit" | "chat_update";
export type Evidence9 = string | null;
export type Confidence9 = number;
export type Source11 =
  "lookup" | "photo_extraction" | "answer" | "voice_note" | "inferred" | "owner_edit" | "chat_update";
export type Evidence10 = string | null;
export type UpdatedAt9 = string;
export type ConfirmedByOwner9 = boolean;
export type Value6 = Quote[] | null;
export type Id3 = string;
export type Text1 = string;
export type SourceKind = "voice_note" | "answer";
export type SourceId = string;
export type Confidence10 = number;
export type Source12 =
  "lookup" | "photo_extraction" | "answer" | "voice_note" | "inferred" | "owner_edit" | "chat_update";
export type Evidence11 = string | null;
export type UpdatedAt10 = string;
export type ConfirmedByOwner10 = boolean;
export type WarmFormal = number;
export type PlayfulSerious = number;
export type TraditionalModern = number;
export type BudgetPremium = number;
export type Confidence11 = number;
export type Source13 =
  "lookup" | "photo_extraction" | "answer" | "voice_note" | "inferred" | "owner_edit" | "chat_update";
export type Evidence12 = string | null;
export type UpdatedAt11 = string;
export type ConfirmedByOwner11 = boolean;
export type Value7 = PhotoRef[] | null;
export type AssetId = string;
export type Tags = string[];
export type Caption = string | null;
export type IsStock = boolean;
export type Confidence12 = number;
export type Source14 =
  "lookup" | "photo_extraction" | "answer" | "voice_note" | "inferred" | "owner_edit" | "chat_update";
export type Evidence13 = string | null;
export type UpdatedAt12 = string;
export type ConfirmedByOwner12 = boolean;
export type Value8 = {
  [k: string]: number;
} | null;
export type Confidence13 = number;
export type Source15 =
  "lookup" | "photo_extraction" | "answer" | "voice_note" | "inferred" | "owner_edit" | "chat_update";
export type Evidence14 = string | null;
export type UpdatedAt13 = string;
export type ConfirmedByOwner13 = boolean;
export type Value9 = Review[] | null;
export type Id4 = string;
export type Author = string;
export type Rating = number | null;
export type Text2 = string;
export type Date = string | null;
export type Source16 = "google" | "owner";
export type Confidence14 = number;
export type Source17 =
  "lookup" | "photo_extraction" | "answer" | "voice_note" | "inferred" | "owner_edit" | "chat_update";
export type Evidence15 = string | null;
export type UpdatedAt14 = string;
export type ConfirmedByOwner14 = boolean;
export type Value10 = number | null;
export type Confidence15 = number;
export type Source18 =
  "lookup" | "photo_extraction" | "answer" | "voice_note" | "inferred" | "owner_edit" | "chat_update";
export type Evidence16 = string | null;
export type UpdatedAt15 = string;
export type ConfirmedByOwner15 = boolean;
export type Value11 = FaqItem[] | null;
export type Id5 = string;
export type Question = string;
export type Answer = string;
export type Source19 =
  "lookup" | "photo_extraction" | "answer" | "voice_note" | "inferred" | "owner_edit" | "chat_update";
export type Confidence16 = number;
export type Source20 =
  "lookup" | "photo_extraction" | "answer" | "voice_note" | "inferred" | "owner_edit" | "chat_update";
export type Evidence17 = string | null;
export type UpdatedAt16 = string;
export type ConfirmedByOwner16 = boolean;

export interface BusinessProfile {
  identity?: Identity;
  location?: Location;
  contact?: Contact;
  hours?: Hours;
  offerings?: ProfileFieldListOffering;
  primary_goal?: ProfileFieldGoal;
  secondary_goal?: ProfileFieldGoal;
  audience?: Audience;
  story?: Story;
  voice?: Voice;
  visual?: Visual;
  proof?: Proof;
  faq?: ProfileFieldListFaqItem;
  site_preferences?: SitePreferences;
}
export interface Identity {
  name?: ProfileFieldStr;
  category?: ProfileFieldCategory;
  subcategory?: ProfileFieldStr;
  tagline_candidates?: ProfileFieldListStr;
  tagline?: ProfileFieldStr;
  year_started?: ProfileFieldInt;
  owner_name?: ProfileFieldStr;
  languages_spoken?: ProfileFieldListStr;
}
export interface ProfileFieldStr {
  value?: Value;
  confidence?: Confidence;
  source?: Source;
  evidence?: Evidence;
  updated_at?: UpdatedAt;
  confirmed_by_owner?: ConfirmedByOwner;
}
export interface ProfileFieldCategory {
  value?: Category | null;
  confidence?: Confidence1;
  source?: Source1;
  evidence?: Evidence1;
  updated_at?: UpdatedAt1;
  confirmed_by_owner?: ConfirmedByOwner1;
}
export interface ProfileFieldListStr {
  value?: Value1;
  confidence?: Confidence2;
  source?: Source2;
  evidence?: Evidence2;
  updated_at?: UpdatedAt2;
  confirmed_by_owner?: ConfirmedByOwner2;
}
export interface ProfileFieldInt {
  value?: Value2;
  confidence?: Confidence3;
  source?: Source3;
  evidence?: Evidence3;
  updated_at?: UpdatedAt3;
  confirmed_by_owner?: ConfirmedByOwner3;
}
export interface Location {
  address?: ProfileFieldStr;
  city?: ProfileFieldStr;
  coords?: ProfileFieldCoords;
  service_area?: ProfileFieldListStr;
  landmark_notes?: ProfileFieldStr;
  parking_notes?: ProfileFieldStr;
}
export interface ProfileFieldCoords {
  value?: Coords | null;
  confidence?: Confidence4;
  source?: Source4;
  evidence?: Evidence4;
  updated_at?: UpdatedAt4;
  confirmed_by_owner?: ConfirmedByOwner4;
}
export interface Coords {
  lat: Lat;
  lng: Lng;
}
export interface Contact {
  phone?: ProfileFieldStr;
  whatsapp?: ProfileFieldStr;
  email?: ProfileFieldStr;
  instagram?: ProfileFieldStr;
  google_maps_url?: ProfileFieldStr;
  website?: ProfileFieldStr;
}
export interface Hours {
  weekly?: ProfileFieldWeeklySchedule;
  exceptions?: ProfileFieldListHoursException;
}
export interface ProfileFieldWeeklySchedule {
  value?: WeeklySchedule | null;
  confidence?: Confidence5;
  source?: Source5;
  evidence?: Evidence5;
  updated_at?: UpdatedAt5;
  confirmed_by_owner?: ConfirmedByOwner5;
}
export interface WeeklySchedule {
  mon?: Mon;
  tue?: Tue;
  wed?: Wed;
  thu?: Thu;
  fri?: Fri;
  sat?: Sat;
  sun?: Sun;
}
export interface TimeRange {
  open: Open;
  close: Close;
}
export interface ProfileFieldListHoursException {
  value?: Value3;
  confidence?: Confidence6;
  source?: Source6;
  evidence?: Evidence6;
  updated_at?: UpdatedAt6;
  confirmed_by_owner?: ConfirmedByOwner6;
}
export interface HoursException {
  id?: Id;
  start_date: StartDate;
  end_date: EndDate;
  closed?: Closed;
  ranges?: Ranges;
  reason?: Reason;
  auto_expire?: AutoExpire;
}
export interface ProfileFieldListOffering {
  value?: Value4;
  confidence?: Confidence7;
  source?: Source8;
  evidence?: Evidence7;
  updated_at?: UpdatedAt7;
  confirmed_by_owner?: ConfirmedByOwner7;
}
export interface Offering {
  id?: Id1;
  name: Name;
  description?: Description;
  price?: Price;
  category?: Category1;
  is_bestseller?: IsBestseller;
  photo_ids?: PhotoIds;
  source?: Source7;
  price_confirmed_at?: PriceConfirmedAt;
}
export interface Price {
  type?: Type;
  amount?: Amount;
  min?: Min;
  max?: Max;
  currency?: Currency;
  unit?: Unit;
}
export interface ProfileFieldGoal {
  value?: Goal | null;
  confidence?: Confidence8;
  source?: Source9;
  evidence?: Evidence8;
  updated_at?: UpdatedAt8;
  confirmed_by_owner?: ConfirmedByOwner8;
}
export interface Audience {
  description?: ProfileFieldStr;
  reasons?: ProfileFieldListReason;
}
export interface ProfileFieldListReason {
  value?: Value5;
  confidence?: Confidence9;
  source?: Source11;
  evidence?: Evidence10;
  updated_at?: UpdatedAt9;
  confirmed_by_owner?: ConfirmedByOwner9;
}
export interface Reason1 {
  id?: Id2;
  text: Text;
  source?: Source10;
  evidence?: Evidence9;
}
export interface Story {
  origin?: ProfileFieldStr;
  differentiators?: ProfileFieldListStr;
  owner_quotes?: ProfileFieldListQuote;
}
export interface ProfileFieldListQuote {
  value?: Value6;
  confidence?: Confidence10;
  source?: Source12;
  evidence?: Evidence11;
  updated_at?: UpdatedAt10;
  confirmed_by_owner?: ConfirmedByOwner10;
}
export interface Quote {
  id?: Id3;
  text: Text1;
  source_kind?: SourceKind;
  source_id: SourceId;
}
export interface Voice {
  sliders?: ProfileFieldVoiceSliders;
  tagline_style?: ProfileFieldStr;
}
export interface ProfileFieldVoiceSliders {
  value?: VoiceSliders | null;
  confidence?: Confidence11;
  source?: Source13;
  evidence?: Evidence12;
  updated_at?: UpdatedAt11;
  confirmed_by_owner?: ConfirmedByOwner11;
}
/**
 * 0.0 = left pole, 1.0 = right pole.
 */
export interface VoiceSliders {
  warm_formal?: WarmFormal;
  playful_serious?: PlayfulSerious;
  traditional_modern?: TraditionalModern;
  budget_premium?: BudgetPremium;
}
export interface Visual {
  logo_asset_id?: ProfileFieldStr;
  brand_colors?: ProfileFieldListStr;
  photos?: ProfileFieldListPhotoRef;
  theme_family_pref?: ProfileFieldDictStrFloat;
}
export interface ProfileFieldListPhotoRef {
  value?: Value7;
  confidence?: Confidence12;
  source?: Source14;
  evidence?: Evidence13;
  updated_at?: UpdatedAt12;
  confirmed_by_owner?: ConfirmedByOwner12;
}
export interface PhotoRef {
  asset_id: AssetId;
  tags?: Tags;
  caption?: Caption;
  is_stock?: IsStock;
}
export interface ProfileFieldDictStrFloat {
  value?: Value8;
  confidence?: Confidence13;
  source?: Source15;
  evidence?: Evidence14;
  updated_at?: UpdatedAt13;
  confirmed_by_owner?: ConfirmedByOwner13;
}
export interface Proof {
  reviews?: ProfileFieldListReview;
  rating?: ProfileFieldFloat;
  review_count?: ProfileFieldInt;
  certifications?: ProfileFieldListStr;
  years_in_business?: ProfileFieldInt;
  notable_customers?: ProfileFieldListStr;
}
export interface ProfileFieldListReview {
  value?: Value9;
  confidence?: Confidence14;
  source?: Source17;
  evidence?: Evidence15;
  updated_at?: UpdatedAt14;
  confirmed_by_owner?: ConfirmedByOwner14;
}
export interface Review {
  id?: Id4;
  author: Author;
  rating?: Rating;
  text: Text2;
  date?: Date;
  source?: Source16;
}
export interface ProfileFieldFloat {
  value?: Value10;
  confidence?: Confidence15;
  source?: Source18;
  evidence?: Evidence16;
  updated_at?: UpdatedAt15;
  confirmed_by_owner?: ConfirmedByOwner15;
}
export interface ProfileFieldListFaqItem {
  value?: Value11;
  confidence?: Confidence16;
  source?: Source20;
  evidence?: Evidence17;
  updated_at?: UpdatedAt16;
  confirmed_by_owner?: ConfirmedByOwner16;
}
export interface FaqItem {
  id?: Id5;
  question: Question;
  answer: Answer;
  source?: Source19;
}
export interface SitePreferences {
  languages?: ProfileFieldListStr;
  pages_wanted?: ProfileFieldListStr;
  hidden_sections?: ProfileFieldListStr;
}
