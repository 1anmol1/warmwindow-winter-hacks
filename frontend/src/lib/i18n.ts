import type { Language } from '../types'

interface Dict {
  tagline: string
  heroHeadline1: string
  heroHeadline2: string
  heroBody: string
  ctaReserve: string
  ctaDemo: string
  navReserve: string
  navPass: string
  navDemo: string
  navCoordinator: string
  navArch: string
  seniorMode: string
  seniorModeOn: string
  step1Title: string
  step2Title: string
  step3Title: string
  earliestLabel: string
  seatTypeLabel: string
  standardSeat: string
  standardDesc: string
  accessibleSeat: string
  accessibleDesc: string
  companionSeat: string
  companionDesc: string
  addCompanion: string
  caregiverToggle: string
  travelBuffer: string
  getRecommendation: string
  confirmSeat: string
  joinWaitlist: string
  noPersonalData: string
  demoNotice: string
  indoorFree: string
  accessibleFree: string
  onWaitlist: string
  lookupTitle: string
  checkInBtn: string
  cancelBtn: string
  rescheduleBtn: string
  downloadTicket: string
}

export const COPY: Record<Language, Dict> = {
  en: {
    tagline: 'A warmer way to wait.',
    heroHeadline1: 'Save your place.',
    heroHeadline2: 'Stay out of the cold.',
    heroBody:
      'WarmWindow helps you find a calm indoor waiting seat before leaving home, so a cold morning visit starts with a little more comfort.',
    ctaReserve: 'Reserve an indoor seat',
    ctaDemo: 'Try interactive demo',
    navReserve: 'Reserve',
    navPass: 'My Pass',
    navDemo: 'Try Demo',
    navCoordinator: 'Coordinator',
    navArch: 'AWS & Design',
    seniorMode: 'Large text mode',
    seniorModeOn: 'Large text: ON',
    step1Title: '1. Choose a service centre',
    step2Title: '2. Find a calm arrival window',
    step3Title: '3. Confirm your indoor seat',
    earliestLabel: 'Earliest arrival time (IST)',
    seatTypeLabel: 'Seating category',
    standardSeat: 'Standard indoor seat',
    standardDesc: 'General heated waiting area. Never uses protected accessible seats.',
    accessibleSeat: 'Accessible seat',
    accessibleDesc: 'Protected priority seating. No medical details required.',
    companionSeat: 'Companion space only',
    companionDesc: 'Side seating reserved for a caregiver or helper.',
    addCompanion: 'Also reserve a companion seat beside me (atomic pairing)',
    caregiverToggle: 'Booking on behalf of someone else (anonymous caregiver booking)',
    travelBuffer: 'Walking / travel buffer (minutes)',
    getRecommendation: 'Check best window',
    confirmSeat: 'Confirm indoor reservation',
    joinWaitlist: 'Join automatic waitlist',
    noPersonalData: 'No names, phone numbers, Aadhaar, addresses, or medical records are ever asked.',
    demoNotice: 'Prototype with fictional venue data. Not an operational government or emergency service.',
    indoorFree: 'Indoor seats open',
    accessibleFree: 'Accessible seats open',
    onWaitlist: 'On waiting list',
    lookupTitle: 'Look up your anonymous pass',
    checkInBtn: 'Check in at venue',
    cancelBtn: 'Cancel & release seat',
    rescheduleBtn: 'Reschedule window',
    downloadTicket: 'Download ticket (SVG)',
  },
  hi: {
    tagline: 'इंतज़ार का एक गर्माहट भरा तरीका।',
    heroHeadline1: 'अपनी जगह सुरक्षित करें।',
    heroHeadline2: 'ठंड में बाहर खड़े न रहें।',
    heroBody:
      'वॉर्मविंडो घर से निकलने से पहले आपको केंद्र के अंदर एक सुरक्षित बैठने की जगह ढूँढने में मदद करता है, ताकि ठंडी सुबह की आपकी यात्रा आरामदायक हो।',
    ctaReserve: 'अंदर की सीट बुक करें',
    ctaDemo: 'इंटरएक्टिव डेमो देखें',
    navReserve: 'सीट बुक करें',
    navPass: 'मेरा पास',
    navDemo: 'डेमो आज़माएँ',
    navCoordinator: 'समन्वयक',
    navArch: 'AWS व डिज़ाइन',
    seniorMode: 'बड़ा टेक्स्ट मोड',
    seniorModeOn: 'बड़ा टेक्स्ट: चालू',
    step1Title: '1. सेवा केंद्र चुनें',
    step2Title: '2. आने का उपयुक्त समय देखें',
    step3Title: '3. अपनी सीट की पुष्टि करें',
    earliestLabel: 'पहुँचने का सबसे पहला समय (IST)',
    seatTypeLabel: 'सीट का प्रकार',
    standardSeat: 'सामान्य इनडोर सीट',
    standardDesc: 'सामान्य प्रतीक्षा कक्ष। सुलभ (Accessible) सीटों का उपयोग कभी नहीं करती।',
    accessibleSeat: 'सुलभ (Accessible) सीट',
    accessibleDesc: 'अलग से सुरक्षित। किसी भी मेडिकल जानकारी की आवश्यकता नहीं।',
    companionSeat: 'केवल सहायक सीट',
    companionDesc: 'देखभाल करने वाले या साथी के लिए बैठने की जगह।',
    addCompanion: 'अपने साथ एक सहायक (companion) सीट भी जोड़ें',
    caregiverToggle: 'किसी अन्य व्यक्ति के लिए बुकिंग (बिना व्यक्तिगत जानकारी के)',
    travelBuffer: 'यात्रा / पैदल समय (मिनट)',
    getRecommendation: 'सबसे अच्छा समय देखें',
    confirmSeat: 'इनडोर सीट पक्की करें',
    joinWaitlist: 'प्रतीक्षा सूची में जुड़ें',
    noPersonalData: 'कोई नाम, फ़ोन नंबर, आधार, पता या स्वास्थ्य जानकारी नहीं ली जाती।',
    demoNotice: 'काल्पनिक केंद्र डेटा वाला प्रोटोटाइप। यह वास्तविक सरकारी या आपातकालीन सेवा नहीं है।',
    indoorFree: 'उपलब्ध इनडोर सीटें',
    accessibleFree: 'उपलब्ध सुलभ सीटें',
    onWaitlist: 'प्रतीक्षा सूची में',
    lookupTitle: 'अपना पास खोजें',
    checkInBtn: 'केंद्र पर चेक-इन करें',
    cancelBtn: 'रद्द करें और सीट छोड़ें',
    rescheduleBtn: 'समय बदलें',
    downloadTicket: 'टिकट डाउनलोड करें',
  },
  mr: {
    tagline: 'वाट पाहण्याचा एक उबदार मार्ग.',
    heroHeadline1: 'तुमची जागा राखून ठेवा.',
    heroHeadline2: 'थंडीत बाहेर उभे राहू नका.',
    heroBody:
      'वॉर्मविंडो घरातून निघण्यापूर्वी केंद्राच्या आत बसण्यासाठी उबदार जागा शोधण्यास मदत करते, जेणेकरून थंड सकाळी तुमची भेट अधिक सोयीची होईल.',
    ctaReserve: 'आतली जागा आरक्षित करा',
    ctaDemo: 'डेमो वापरून पहा',
    navReserve: 'आरक्षण',
    navPass: 'माझा पास',
    navDemo: 'डेमो पहा',
    navCoordinator: 'समन्वयक',
    navArch: 'AWS व रचना',
    seniorMode: 'मोठे अक्षर मोड',
    seniorModeOn: 'मोठे अक्षर: सुरू',
    step1Title: '1. सेवा केंद्र निवडा',
    step2Title: '2. योग्य येण्याची वेळ शोधा',
    step3Title: '3. तुमची जागा निश्चित करा',
    earliestLabel: 'येण्याची सर्वात लवकर वेळ (IST)',
    seatTypeLabel: 'आसनाचा प्रकार',
    standardSeat: 'सामान्य आतील सीट',
    standardDesc: 'सामान्य प्रतीक्षा कक्ष. राखीव सुलभ सीट वापरली जात नाही.',
    accessibleSeat: 'सुलभ (Accessible) सीट',
    accessibleDesc: 'स्वतंत्रपणे सुरक्षित. कोणतीही वैद्यकीय माहिती आवश्यक नाही.',
    companionSeat: 'केवळ सहकाऱ्यासाठी सीट',
    companionDesc: 'मदतनीस किंवा काळजी घेणाऱ्यासाठी राखीव जागा.',
    addCompanion: 'माझ्यासोबत सहकाऱ्याची (companion) सीटही जोडा',
    caregiverToggle: 'दुसऱ्या व्यक्तीसाठी आरक्षण (निनावी)',
    travelBuffer: 'प्रवास / चालण्याचा वेळ (मिनिटे)',
    getRecommendation: 'सर्वोत्तम वेळ तपासा',
    confirmSeat: 'आतील जागा निश्चित करा',
    joinWaitlist: 'प्रतीक्षा यादीत सामील व्हा',
    noPersonalData: 'नाव, फोन नंबर, आधार, पत्ता किंवा वैद्यकीय माहिती मागितली जात नाही.',
    demoNotice: 'काल्पनिक केंद्र माहितीसह प्रोटोटाइप. ही प्रत्यक्ष सरकारी किंवा आपत्कालीन सेवा नाही.',
    indoorFree: 'मोकळ्या आतील सीट्स',
    accessibleFree: 'मोकळ्या सुलभ सीट्स',
    onWaitlist: 'प्रतीक्षा यादीत',
    lookupTitle: 'तुमचा पास शोधा',
    checkInBtn: 'केंद्रावर चेक-इन करा',
    cancelBtn: 'रद्द करा व सीट मोकळी करा',
    rescheduleBtn: 'वेळ बदला',
    downloadTicket: 'तिकीट डाउनलोड करा',
  },
}
