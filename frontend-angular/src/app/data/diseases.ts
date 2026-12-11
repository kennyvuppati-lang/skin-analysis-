// Disease database for questionnaire analysis
export interface DiseaseRecord {
  name: string;
  symptoms: string[];
  coreSymptoms?: string[];
  risk?: 'low' | 'medium' | 'high';
  notes?: string;
}

export const DISEASE_DATABASE: DiseaseRecord[] = [
  // HIGH-RISK CANCERS
  {
    name: 'BCC',
    symptoms: [
      'notHealing','slowlyEnlarging','pink','crusty','scabReturning',
      'smooth','raised','ulcer','bleeding','crater','shiny'
    ],
    coreSymptoms: ['notHealing','slowlyEnlarging','pink','raised'],
    risk: 'high'
  },
  {
    name: 'SCC',
    symptoms: [
      'ulcer','scabby','painful','fastGrowing','bleeding','rough',
      'weeping','crusty','crater'
    ],
    coreSymptoms: ['ulcer','fastGrowing','painful','bleeding'],
    risk: 'high'
  },
  {
    name: 'BowensDisease',
    symptoms: ['red','scaly','rough','patch','slowlyEnlarging','notHealing'],
    coreSymptoms: ['scaly','rough','notHealing'],
    risk: 'high'
  },
  {
    name: 'Keratoacanthoma',
    symptoms: ['fastGrowing','painful','ulcer','lump','crusty','crater'],
    coreSymptoms: ['fastGrowing','ulcer','painful'],
    risk: 'high'
  },
  // PRECANCEROUS
  {
    name: 'ActinicKeratosis',
    symptoms: ['rough','flaky','scaly','red','crusty','notHealing','dry'],
    coreSymptoms: ['rough','scaly','flaky'],
    risk: 'medium'
  },
  {
    name: 'SolarKeratosis',
    symptoms: ['rough','flaky','dry','red','crusty','scaly'],
    coreSymptoms: ['rough','flaky','crusty'],
    risk: 'medium'
  },
  // BENIGN GROWTHS
  {
    name: 'SeborrhoeicKeratosis',
    symptoms: ['warty','rough','scabby','brown','dry','flaky'],
    coreSymptoms: ['warty','rough','brown'],
    risk: 'low'
  },
  {
    name: 'ViralWart',
    symptoms: ['warty','rough','itchy','dry','scaly','lump','fastGrowing'],
    coreSymptoms: ['warty','rough','lump'],
    risk: 'low'
  },
  {
    name: 'Dermatofibroma',
    symptoms: ['firm','round','brown','scabby'],
    coreSymptoms: ['firm','round','brown'],
    risk: 'low'
  },
  {
    name: 'SebaceousHyperplasia',
    symptoms: ['lump','smooth','yellow'],
    coreSymptoms: ['smooth','yellow'],
    risk: 'low'
  },
  {
    name: 'EpidermoidCyst',
    symptoms: ['lump','round','smooth','painful','growing'],
    coreSymptoms: ['lump','smooth','painful'],
    risk: 'low'
  },
  {
    name: 'MyxoidCyst',
    symptoms: ['lump','round','ulcer','weeping'],
    coreSymptoms: ['lump','round'],
    risk: 'low'
  },
  {
    name: 'Keloid',
    symptoms: ['growing','painful','itchy','lump','firm'],
    coreSymptoms: ['firm','lump','growing'],
    risk: 'low'
  },
  {
    name: 'Lipoma',
    symptoms: ['lump','soft'],
    coreSymptoms: ['soft','lump'],
    risk: 'low'
  },
  {
    name: 'SkinTag',
    symptoms: ['soft','lump'],
    coreSymptoms: ['soft','lump'],
    risk: 'low'
  },
  {
    name: 'PyogenicGranuloma',
    symptoms: ['bleeding','red','smooth','fastGrowing','ulcer','weeping'],
    coreSymptoms: ['bleeding','fastGrowing','smooth'],
    risk: 'medium'
  },
  {
    name: 'Hemangioma',
    symptoms: ['red','purple','smooth','soft','blanching'],
    coreSymptoms: ['red','purple','smooth'],
    risk: 'low'
  },
  {
    name: 'GranulomaAnnulare',
    symptoms: ['ring','raised','skinColored','red','smooth'],
    coreSymptoms: ['ring','raised','smooth'],
    risk: 'low'
  },
  // MOLES
  {
    name: 'MelanocyticNevus',
    symptoms: ['brown','round','flat','moleLike'],
    coreSymptoms: ['brown','round','flat'],
    risk: 'low'
  },
  {
    name: 'AtypicalMole',
    symptoms: ['brown','black','irregular','growing','colorChange','bleeding'],
    coreSymptoms: ['irregular','colorChange','black'],
    risk: 'medium'
  },
  // RASHES
  {
    name: 'Psoriasis',
    symptoms: ['red','scaly','flaky','itchy','dry','patch','bleeding'],
    coreSymptoms: ['scaly','patch','flaky'],
    risk: 'low'
  },
  {
    name: 'Eczema',
    symptoms: ['itchy','red','dry','flaky','scaly','rough','weeping'],
    coreSymptoms: ['itchy','dry','flaky'],
    risk: 'low'
  },
  {
    name: 'NummularDermatitis',
    symptoms: ['patch','itchy','red','dry','flaky'],
    coreSymptoms: ['patch','itchy','dry'],
    risk: 'low'
  },
  {
    name: 'ContactDermatitis',
    symptoms: ['red','itchy','rash','dry'],
    coreSymptoms: ['itchy','red'],
    risk: 'low'
  },
  {
    name: 'DiscoidEczema',
    symptoms: ['round','coinShaped','red','itchy','flaky','dry'],
    coreSymptoms: ['round','itchy','flaky'],
    risk: 'low'
  },
  {
    name: 'SeborrhoeicDermatitis',
    symptoms: ['red','flaky','greasy','itchy','scaly','patch'],
    coreSymptoms: ['greasy','flaky','red'],
    risk: 'low'
  },
  {
    name: 'PerioralDermatitis',
    symptoms: ['red','spots','itchy','burning','dry','flaky'],
    coreSymptoms: ['red','spots','flaky'],
    risk: 'low'
  },
  {
    name: 'PityriasisRosea',
    symptoms: ['red','patch','flaky','itchy','oval','heraldPatch'],
    coreSymptoms: ['heraldPatch','patch','flaky'],
    risk: 'low'
  },
  {
    name: 'PityriasisVersicolor',
    symptoms: ['patch','flaky','discolored','itchy','dry'],
    coreSymptoms: ['discolored','patch','flaky'],
    risk: 'low'
  },
  {
    name: 'Pompholyx',
    symptoms: ['blistering','itchy','patch','weeping','dry'],
    coreSymptoms: ['blistering','itchy'],
    risk: 'low'
  },
  // INFECTIONS
  {
    name: 'Folliculitis',
    symptoms: ['spots','itchy','painful','red','weeping'],
    coreSymptoms: ['spots','painful','weeping'],
    risk: 'medium'
  },
  {
    name: 'Impetigo',
    symptoms: ['crusty','weeping','red','sore','itchy'],
    coreSymptoms: ['crusty','weeping','red'],
    risk: 'medium'
  },
  {
    name: 'Tinea',
    symptoms: ['red','itchy','patch','scaly','dry'],
    coreSymptoms: ['scaly','itchy','patch'],
    risk: 'low'
  },
  {
    name: 'FungalNailInfection',
    symptoms: ['growing','smelly','painful','dry','flaky'],
    coreSymptoms: ['smelly','flaky','painful'],
    risk: 'low'
  },
  {
    name: 'Cellulitis',
    symptoms: ['red','hot','swelling','painful','spreading','tender'],
    coreSymptoms: ['red','hot','swelling','spreading'],
    risk: 'high'
  },
  {
    name: 'Boil',
    symptoms: ['painful','lump','red','hot','weeping'],
    coreSymptoms: ['painful','lump','weeping'],
    risk: 'medium'
  },
  {
    name: 'Abscess',
    symptoms: ['painful','hot','swelling','lump','weeping'],
    coreSymptoms: ['painful','lump','weeping'],
    risk: 'medium'
  },
  {
    name: 'HidradenitisSuppurativa',
    symptoms: ['painful','lump','smelly','weeping','boils','recurrent','groin','armpit'],
    coreSymptoms: ['painful','smelly','lump'],
    risk: 'medium'
  },
  // AUTOIMMUNE / OTHER
  {
    name: 'Rosacea',
    symptoms: ['red','flushing','spots','itchy','hot'],
    coreSymptoms: ['red','flushing','hot'],
    risk: 'low'
  },
  {
    name: 'LichenPlanus',
    symptoms: ['itchy','spots','flat','purple'],
    coreSymptoms: ['purple','flat','itchy'],
    risk: 'low'
  },
  {
    name: 'LichenSimplexChronicus',
    symptoms: ['itchy','thick','rough','patch','dry'],
    coreSymptoms: ['itchy','thick','rough'],
    risk: 'low'
  },
  {
    name: 'KeratosisPilaris',
    symptoms: ['rough','dry','spots'],
    coreSymptoms: ['rough','dry'],
    risk: 'low'
  },
  {
    name: 'Urticaria',
    symptoms: ['hives','itchy','red','hot','comesAndGoes'],
    coreSymptoms: ['hives','comesAndGoes'],
    risk: 'low'
  },
  {
    name: 'Scabies',
    symptoms: ['itchy','spots','red','worseningAtNight'],
    coreSymptoms: ['itchy','worseningAtNight'],
    risk: 'medium'
  },
  {
    name: 'AlopeciaAreata',
    symptoms: ['hairLoss','baldPatch','smooth','round'],
    coreSymptoms: ['hairLoss','baldPatch'],
    risk: 'medium'
  },
  // NAIL CONDITIONS
  {
    name: 'Melanonychia',
    symptoms: ['nailPigment','brown','black','streak','changing'],
    coreSymptoms: ['streak','changing','black'],
    risk: 'high'
  },
  {
    name: 'Onychogryphosis',
    symptoms: ['thickNail','curvedNail','discolored','painful'],
    coreSymptoms: ['thickNail','curvedNail'],
    risk: 'low'
  },
  // VIRAL
  {
    name: 'Shingles',
    symptoms: ['painful','rash','blistering','patch','hot'],
    coreSymptoms: ['blistering','painful','rash'],
    risk: 'medium'
  },
  {
    name: 'HerpesSimplex',
    symptoms: ['blisters','painful','weeping'],
    coreSymptoms: ['blisters','painful'],
    risk: 'medium'
  },
  {
    name: 'Molluscum',
    symptoms: ['spots','smooth'],
    coreSymptoms: ['smooth','spots'],
    risk: 'low'
  },
  // COLD INJURY
  {
    name: 'Chilblains',
    symptoms: ['red','hot','painful','itchy','swelling'],
    coreSymptoms: ['red','hot','swelling'],
    risk: 'low'
  }
];
