// ---------- languages: the globe button in the top bar ----------
// The app is written in English. This file swaps the words you SEE for another language.
// It watches the page, so new boxes (quiz, popups, messages) are translated too.
// Add a word: put the English text on the left, the translation on the right.
// Long pages (Legal, FAQ) and Lumi's AI answers stay in English for now.
(() => {
  const LANGS = { en: "English", fr: "Français", es: "Español", de: "Deutsch", pt: "Português" };
  const W = {
    // top bar, footer
    "App": ["App", "App", "App", "App"],
    "Pricing": ["Tarifs", "Precios", "Preise", "Preços"],
    "FAQ": ["FAQ", "Preguntas", "FAQ", "Perguntas"],
    "About": ["À propos", "Nosotros", "Über uns", "Sobre"],
    "Contact": ["Contact", "Contacto", "Kontakt", "Contato"],
    "Back": ["Retour", "Volver", "Zurück", "Voltar"],
    "Log in": ["Se connecter", "Iniciar sesión", "Anmelden", "Entrar"],
    "Sign up": ["S'inscrire", "Registrarse", "Registrieren", "Criar conta"],
    "Free": ["Gratuit", "Gratis", "Kostenlos", "Grátis"],
    "Premium": ["Premium", "Premium", "Premium", "Premium"],
    "Product": ["Produit", "Producto", "Produkt", "Produto"],
    "Open the app": ["Ouvrir l'app", "Abrir la app", "App öffnen", "Abrir o app"],
    "Company": ["Entreprise", "Empresa", "Unternehmen", "Empresa"],
    "About us": ["À propos", "Sobre nosotros", "Über uns", "Sobre nós"],
    "Contact us": ["Nous contacter", "Contáctanos", "Kontakt", "Fale conosco"],
    "Legal": ["Mentions", "Legal", "Rechtliches", "Legal"],
    "Legal notice": ["Mentions légales", "Aviso legal", "Impressum", "Aviso legal"],
    "Privacy": ["Confidentialité", "Privacidad", "Datenschutz", "Privacidade"],
    "Cookies": ["Cookies", "Cookies", "Cookies", "Cookies"],
    "Terms of use and sale": ["CGU et CGV", "Términos de uso y venta", "Nutzungs- und Verkaufsbedingungen", "Termos de uso e venda"],
    "Made with care by Lumi": ["Fait avec soin par Lumi", "Hecho con cariño por Lumi", "Mit Liebe gemacht von Lumi", "Feito com carinho pela Lumi"],
    "Turn any course into a quiz that remembers your mistakes.": ["Transformez n'importe quel cours en quiz qui se souvient de vos erreurs.", "Convierte cualquier curso en un quiz que recuerda tus errores.", "Mach aus jedem Kurs ein Quiz, das sich deine Fehler merkt.", "Transforme qualquer curso em um quiz que lembra dos seus erros."],
    "Turn any course into a quiz that remembers your mistakes. Learn with Lumi, one glow at a time.": ["Transformez n'importe quel cours en quiz qui se souvient de vos erreurs. Apprenez avec Lumi, une lueur à la fois.", "Convierte cualquier curso en un quiz que recuerda tus errores. Aprende con Lumi, un destello a la vez.", "Mach aus jedem Kurs ein Quiz, das sich deine Fehler merkt. Lerne mit Lumi, ein Leuchten nach dem anderen.", "Transforme qualquer curso em um quiz que lembra dos seus erros. Aprenda com a Lumi, um brilho de cada vez."],
    "Learn with Lumi, one glow at a time.": ["Apprenez avec Lumi, une lueur à la fois.", "Aprende con Lumi, un destello a la vez.", "Lerne mit Lumi, ein Leuchten nach dem anderen.", "Aprenda com a Lumi, um brilho de cada vez."],
    "Still have a question?": ["Encore une question ?", "¿Aún tienes una pregunta?", "Noch eine Frage?", "Ainda tem uma pergunta?"],
    "Lumi's team answers in less than 2 days.": ["L'équipe de Lumi répond en moins de 2 jours.", "El equipo de Lumi responde en menos de 2 días.", "Lumis Team antwortet in weniger als 2 Tagen.", "A equipe da Lumi responde em menos de 2 dias."],
    "Back to top": ["Haut de page", "Volver arriba", "Nach oben", "Voltar ao topo"],
    // welcome page
    "Learn anything,": ["Apprenez tout,", "Aprende lo que sea,", "Lerne alles,", "Aprenda qualquer coisa,"],
    "one glow at a time.": ["une lueur à la fois.", "un destello a la vez.", "ein Leuchten nach dem anderen.", "um brilho de cada vez."],
    "Hi, I'm Lumi! Give me your course. I make quizzes, remember what you find hard, and explain everything in easy words.": ["Salut, je suis Lumi ! Donne-moi ton cours. Je fais des quiz, je retiens ce qui est difficile pour toi et j'explique tout avec des mots simples.", "¡Hola, soy Lumi! Dame tu curso. Hago quizzes, recuerdo lo que te cuesta y lo explico todo con palabras sencillas.", "Hallo, ich bin Lumi! Gib mir deinen Kurs. Ich mache Quizze, merke mir, was dir schwerfällt, und erkläre alles in einfachen Worten.", "Oi, eu sou a Lumi! Me dê seu curso. Eu faço quizzes, lembro o que é difícil para você e explico tudo com palavras simples."],
    "PDF, Word, PowerPoint, text": ["PDF, Word, PowerPoint, texte", "PDF, Word, PowerPoint, texto", "PDF, Word, PowerPoint, Text", "PDF, Word, PowerPoint, texto"],
    "Smart quizzes": ["Quiz intelligents", "Quizzes inteligentes", "Schlaue Quizze", "Quizzes inteligentes"],
    "Scores like 8 / 10": ["Des notes comme 8 / 10", "Notas como 8 / 10", "Punkte wie 8 / 10", "Notas como 8 / 10"],
    "Ask Lumi anything": ["Demande tout à Lumi", "Pregúntale lo que sea a Lumi", "Frag Lumi alles", "Pergunte qualquer coisa à Lumi"],
    "Welcome to LumiLearn": ["Bienvenue sur LumiLearn", "Bienvenido a LumiLearn", "Willkommen bei LumiLearn", "Bem-vindo ao LumiLearn"],
    "Free to start. No card needed.": ["Gratuit pour commencer. Sans carte bancaire.", "Gratis para empezar. Sin tarjeta.", "Kostenlos starten. Keine Karte nötig.", "Grátis para começar. Sem cartão."],
    "Email": ["E-mail", "Correo", "E-Mail", "E-mail"],
    "Password": ["Mot de passe", "Contraseña", "Passwort", "Senha"],
    "Make a strong password": ["Choisis un mot de passe solide", "Crea una contraseña segura", "Wähle ein starkes Passwort", "Crie uma senha forte"],
    "Your password": ["Ton mot de passe", "Tu contraseña", "Dein Passwort", "Sua senha"],
    "8 characters or more": ["8 caractères ou plus", "8 caracteres o más", "8 Zeichen oder mehr", "8 caracteres ou mais"],
    "one capital letter": ["une majuscule", "una mayúscula", "ein Großbuchstabe", "uma letra maiúscula"],
    "small letters": ["des minuscules", "minúsculas", "Kleinbuchstaben", "letras minúsculas"],
    "one number": ["un chiffre", "un número", "eine Zahl", "um número"],
    "one symbol (! ? # @ …)": ["un symbole (! ? # @ …)", "un símbolo (! ? # @ …)", "ein Symbol (! ? # @ …)", "um símbolo (! ? # @ …)"],
    "I accept the": ["J'accepte les", "Acepto las", "Ich akzeptiere die", "Aceito as"],
    "terms and privacy rules": ["conditions et règles de confidentialité", "condiciones y normas de privacidad", "Bedingungen und Datenschutzregeln", "condições e regras de privacidade"],
    "Make my account": ["Créer mon compte", "Crear mi cuenta", "Konto erstellen", "Criar minha conta"],
    "Forgot your password?": ["Mot de passe oublié ?", "¿Olvidaste tu contraseña?", "Passwort vergessen?", "Esqueceu a senha?"],
    "Continue with Google": ["Continuer avec Google", "Continuar con Google", "Weiter mit Google", "Continuar com o Google"],
    "AI can be wrong. Check the page it shows you.": ["L'IA peut se tromper. Vérifie la page qu'elle te montre.", "La IA puede equivocarse. Revisa la página que te muestra.", "KI kann sich irren. Prüfe die Seite, die sie dir zeigt.", "A IA pode errar. Confira a página que ela mostra."],
    "Check your email": ["Regarde tes e-mails", "Revisa tu correo", "Schau in deine E-Mails", "Confira seu e-mail"],
    "Send a new code": ["Envoyer un nouveau code", "Enviar un código nuevo", "Neuen Code senden", "Enviar um novo código"],
    "Send me a code": ["Envoie-moi un code", "Envíame un código", "Schick mir einen Code", "Me envie um código"],
    "Make a new password": ["Créer un nouveau mot de passe", "Crear una contraseña nueva", "Neues Passwort erstellen", "Criar uma nova senha"],
    "Save my new password": ["Enregistrer mon mot de passe", "Guardar mi contraseña", "Neues Passwort speichern", "Salvar minha nova senha"],
    "Write it again": ["Écris-le encore", "Escríbela otra vez", "Noch einmal eingeben", "Digite de novo"],
    "Unlimited uploads and questions": ["Envois et questions illimités", "Subidas y preguntas ilimitadas", "Unbegrenzte Uploads und Fragen", "Envios e perguntas ilimitados"],
    "Cancel any time": ["Résiliable à tout moment", "Cancela cuando quieras", "Jederzeit kündbar", "Cancele quando quiser"],
    "See all the details": ["Voir tous les détails", "Ver todos los detalles", "Alle Details ansehen", "Ver todos os detalhes"],
    "per month": ["par mois", "al mes", "pro Monat", "por mês"],
    "per year": ["par an", "al año", "pro Jahr", "por ano"],
    "Monthly": ["Mensuel", "Mensual", "Monatlich", "Mensal"],
    "Yearly": ["Annuel", "Anual", "Jährlich", "Anual"],
    "Save 33%": ["Économise 33 %", "Ahorra 33 %", "Spare 33 %", "Economize 33%"],
    "Go Premium · Monthly": ["Passer Premium · Mensuel", "Hazte Premium · Mensual", "Premium holen · Monatlich", "Seja Premium · Mensal"],
    "Go Premium · Yearly": ["Passer Premium · Annuel", "Hazte Premium · Anual", "Premium holen · Jährlich", "Seja Premium · Anual"],
    "Welcome gift for new members": ["Cadeau de bienvenue pour les nouveaux membres", "Regalo de bienvenida para nuevos miembros", "Willkommensgeschenk für neue Mitglieder", "Presente de boas-vindas para novos membros"],
    "Claim my gift": ["Profiter du cadeau", "Reclamar mi regalo", "Geschenk sichern", "Pegar meu presente"],
    "How Lumi helps you learn": ["Comment Lumi t'aide à apprendre", "Cómo Lumi te ayuda a aprender", "Wie Lumi dir beim Lernen hilft", "Como a Lumi ajuda você a aprender"],
    "Three steps. Two minutes a day. Your brain does the rest.": ["Trois étapes. Deux minutes par jour. Ton cerveau fait le reste.", "Tres pasos. Dos minutos al día. Tu cerebro hace el resto.", "Drei Schritte. Zwei Minuten am Tag. Dein Gehirn macht den Rest.", "Três passos. Dois minutos por dia. Seu cérebro faz o resto."],
    "1. Upload your course": ["1. Envoie ton cours", "1. Sube tu curso", "1. Kurs hochladen", "1. Envie seu curso"],
    "2. Play your quiz": ["2. Joue ton quiz", "2. Juega tu quiz", "2. Quiz spielen", "2. Jogue seu quiz"],
    "3. Remember forever": ["3. Retiens pour toujours", "3. Recuerda para siempre", "3. Für immer merken", "3. Lembre para sempre"],
    "PDF, Word, PowerPoint, Excel, text and more.": ["PDF, Word, PowerPoint, Excel, texte et plus.", "PDF, Word, PowerPoint, Excel, texto y más.", "PDF, Word, PowerPoint, Excel, Text und mehr.", "PDF, Word, PowerPoint, Excel, texto e mais."],
    "Answer the questions and see your score, like 8 / 10.": ["Réponds aux questions et vois ta note, comme 8 / 10.", "Responde las preguntas y mira tu nota, como 8 / 10.", "Beantworte die Fragen und sieh deine Punkte, wie 8 / 10.", "Responda às perguntas e veja sua nota, como 8 / 10."],
    "Hard questions come back until you know them.": ["Les questions difficiles reviennent jusqu'à ce que tu les saches.", "Las preguntas difíciles vuelven hasta que las sepas.", "Schwere Fragen kommen wieder, bis du sie kannst.", "As perguntas difíceis voltam até você saber."],
    "Learning is better together": ["Apprendre, c'est mieux ensemble", "Aprender es mejor juntos", "Gemeinsam lernt es sich besser", "Aprender é melhor juntos"],
    "Share LumiLearn with your class. Everybody uploads their course and practises 5 minutes a day.": ["Partage LumiLearn avec ta classe. Chacun envoie son cours et s'entraîne 5 minutes par jour.", "Comparte LumiLearn con tu clase. Cada uno sube su curso y practica 5 minutos al día.", "Teile LumiLearn mit deiner Klasse. Alle laden ihren Kurs hoch und üben 5 Minuten am Tag.", "Compartilhe o LumiLearn com sua turma. Cada um envia seu curso e pratica 5 minutos por dia."],
    "For school, university and work": ["Pour l'école, la fac et le travail", "Para el colegio, la universidad y el trabajo", "Für Schule, Uni und Beruf", "Para escola, faculdade e trabalho"],
    "On your phone, tablet or computer": ["Sur ton téléphone, ta tablette ou ton ordinateur", "En tu móvil, tableta u ordenador", "Auf Handy, Tablet oder Computer", "No celular, tablet ou computador"],
    "Lumi answers in easy words": ["Lumi répond avec des mots simples", "Lumi responde con palabras sencillas", "Lumi antwortet in einfachen Worten", "A Lumi responde com palavras simples"],
    // the app
    "What shall we learn today?": ["Qu'apprenons-nous aujourd'hui ?", "¿Qué aprendemos hoy?", "Was lernen wir heute?", "O que vamos aprender hoje?"],
    "Upload a course to get a quiz, practise the cards Lumi picked for today, or just ask a question.": ["Envoie un cours pour avoir un quiz, révise les cartes choisies par Lumi pour aujourd'hui, ou pose simplement une question.", "Sube un curso para tener un quiz, practica las tarjetas que Lumi eligió para hoy o simplemente haz una pregunta.", "Lade einen Kurs hoch und bekomme ein Quiz, übe Lumis Karten für heute oder stell einfach eine Frage.", "Envie um curso para ganhar um quiz, pratique os cartões que a Lumi escolheu para hoje ou só faça uma pergunta."],
    "Make a quiz from your course": ["Crée un quiz à partir de ton cours", "Crea un quiz con tu curso", "Mach ein Quiz aus deinem Kurs", "Crie um quiz com seu curso"],
    "PDF, Word, PowerPoint, Excel, text, web pages and more.": ["PDF, Word, PowerPoint, Excel, texte, pages web et plus.", "PDF, Word, PowerPoint, Excel, texto, páginas web y más.", "PDF, Word, PowerPoint, Excel, Text, Webseiten und mehr.", "PDF, Word, PowerPoint, Excel, texto, páginas da web e mais."],
    "Your course": ["Ton cours", "Tu curso", "Dein Kurs", "Seu curso"],
    "Drop your course here, or click to choose": ["Dépose ton cours ici, ou clique pour choisir", "Suelta tu curso aquí o haz clic para elegir", "Leg deinen Kurs hier ab oder klicke zum Auswählen", "Solte seu curso aqui ou clique para escolher"],
    "Questions": ["Questions", "Preguntas", "Fragen", "Perguntas"],
    "Make my quiz": ["Créer mon quiz", "Crear mi quiz", "Quiz erstellen", "Criar meu quiz"],
    "Unlimited uploads": ["Envois illimités", "Subidas ilimitadas", "Unbegrenzte Uploads", "Envios ilimitados"],
    "Lumi is reading your course": ["Lumi lit ton cours", "Lumi está leyendo tu curso", "Lumi liest deinen Kurs", "A Lumi está lendo seu curso"],
    "Lumi is writing your questions": ["Lumi écrit tes questions", "Lumi está escribiendo tus preguntas", "Lumi schreibt deine Fragen", "A Lumi está escrevendo suas perguntas"],
    "Play my quiz now": ["Jouer mon quiz maintenant", "Jugar mi quiz ahora", "Quiz jetzt spielen", "Jogar meu quiz agora"],
    "Ask Lumi": ["Demander à Lumi", "Pregúntale a Lumi", "Frag Lumi", "Pergunte à Lumi"],
    "Ask anything. Lumi answers in easy words and shows the page.": ["Demande tout. Lumi répond avec des mots simples et montre la page.", "Pregunta lo que sea. Lumi responde con palabras sencillas y muestra la página.", "Frag alles. Lumi antwortet einfach und zeigt die Seite.", "Pergunte qualquer coisa. A Lumi responde com palavras simples e mostra a página."],
    "Hi! I'm Lumi. Ask me anything about your course, or anything you're curious about.": ["Salut ! Je suis Lumi. Pose-moi une question sur ton cours, ou sur tout ce qui te rend curieux.", "¡Hola! Soy Lumi. Pregúntame lo que quieras sobre tu curso o sobre lo que te dé curiosidad.", "Hallo! Ich bin Lumi. Frag mich etwas zu deinem Kurs oder zu allem, was dich interessiert.", "Oi! Eu sou a Lumi. Pergunte qualquer coisa sobre seu curso ou sobre o que você tiver curiosidade."],
    "Ask": ["Demander", "Preguntar", "Fragen", "Perguntar"],
    "Explain the main idea": ["Explique l'idée principale", "Explica la idea principal", "Erkläre die Hauptidee", "Explique a ideia principal"],
    "Give me an example": ["Donne-moi un exemple", "Dame un ejemplo", "Gib mir ein Beispiel", "Me dê um exemplo"],
    "What should I study first?": ["Que dois-je étudier en premier ?", "¿Qué debo estudiar primero?", "Was soll ich zuerst lernen?", "O que devo estudar primeiro?"],
    "Lumi is thinking": ["Lumi réfléchit", "Lumi está pensando", "Lumi denkt nach", "A Lumi está pensando"],
    "Practice today": ["Entraînement du jour", "Práctica de hoy", "Heute üben", "Prática de hoje"],
    "Hard questions come back soon. Easy ones come back later.": ["Les questions difficiles reviennent vite. Les faciles reviennent plus tard.", "Las preguntas difíciles vuelven pronto. Las fáciles, más tarde.", "Schwere Fragen kommen bald wieder, leichte später.", "As perguntas difíceis voltam logo. As fáceis, mais tarde."],
    "All done for today!": ["Tout est fait pour aujourd'hui !", "¡Todo listo por hoy!", "Für heute alles erledigt!", "Tudo pronto por hoje!"],
    "You have no cards to answer right now.": ["Tu n'as aucune carte à répondre pour l'instant.", "No tienes tarjetas para responder ahora.", "Du hast gerade keine Karten zu beantworten.", "Você não tem cartões para responder agora."],
    "Make a new quiz": ["Créer un nouveau quiz", "Crear un quiz nuevo", "Neues Quiz erstellen", "Criar um novo quiz"],
    "No cards yet": ["Pas encore de cartes", "Aún no hay tarjetas", "Noch keine Karten", "Ainda sem cartões"],
    "Your quiz": ["Ton quiz", "Tu quiz", "Dein Quiz", "Seu quiz"],
    "Answer every question. Your score comes at the end.": ["Réponds à chaque question. Ta note arrive à la fin.", "Responde todas las preguntas. Tu nota llega al final.", "Beantworte jede Frage. Deine Punkte kommen am Ende.", "Responda todas as perguntas. Sua nota vem no final."],
    "See my score": ["Voir ma note", "Ver mi nota", "Meine Punkte ansehen", "Ver minha nota"],
    "Next question →": ["Question suivante →", "Siguiente pregunta →", "Nächste Frage →", "Próxima pergunta →"],
    "Your score": ["Ta note", "Tu nota", "Deine Punkte", "Sua nota"],
    "Here is how you did in this quiz.": ["Voici ton résultat à ce quiz.", "Así te fue en este quiz.", "So lief dieses Quiz.", "Veja como você foi neste quiz."],
    "Perfect! You are glowing!": ["Parfait ! Tu brilles !", "¡Perfecto! ¡Estás brillando!", "Perfekt! Du leuchtest!", "Perfeito! Você está brilhando!"],
    "Brilliant work!": ["Super travail !", "¡Trabajo brillante!", "Großartige Arbeit!", "Trabalho brilhante!"],
    "Good job! A little more practice.": ["Bien joué ! Encore un peu d'entraînement.", "¡Buen trabajo! Un poco más de práctica.", "Gut gemacht! Noch ein bisschen üben.", "Bom trabalho! Só mais um pouco de prática."],
    "Nice try! Lumi will help you with the hard ones.": ["Bel essai ! Lumi t'aidera avec les difficiles.", "¡Buen intento! Lumi te ayudará con las difíciles.", "Guter Versuch! Lumi hilft dir bei den schweren.", "Boa tentativa! A Lumi vai ajudar com as difíceis."],
    "Learn these again (they come back tomorrow):": ["Révise celles-ci (elles reviennent demain) :", "Repasa estas (vuelven mañana):", "Lerne diese noch einmal (sie kommen morgen wieder):", "Estude de novo (elas voltam amanhã):"],
    "Keep practising →": ["Continuer à m'entraîner →", "Seguir practicando →", "Weiter üben →", "Continuar praticando →"],
    "Your progress": ["Tes progrès", "Tu progreso", "Dein Fortschritt", "Seu progresso"],
    "Every glow counts. Here is how you are growing.": ["Chaque lueur compte. Voici comment tu progresses.", "Cada destello cuenta. Así estás creciendo.", "Jedes Leuchten zählt. So wächst du.", "Cada brilho conta. Veja como você está crescendo."],
    "right": ["bonnes", "correctas", "richtig", "certas"],
    "wrong": ["erreurs", "errores", "falsch", "erros"],
    "score": ["note", "nota", "Punkte", "nota"],
    "vs last quiz": ["vs dernier quiz", "vs último quiz", "vs letztes Quiz", "vs último quiz"],
    "Your last scores": ["Tes dernières notes", "Tus últimas notas", "Deine letzten Ergebnisse", "Suas últimas notas"],
    "Past quizzes": ["Quiz passés", "Quizzes anteriores", "Frühere Quizze", "Quizzes anteriores"],
    "Your first score! Do another quiz and Lumi shows how much you improve.": ["Ta première note ! Fais un autre quiz et Lumi te montre tes progrès.", "¡Tu primera nota! Haz otro quiz y Lumi te mostrará cuánto mejoras.", "Dein erstes Ergebnis! Mach noch ein Quiz und Lumi zeigt, wie sehr du dich verbesserst.", "Sua primeira nota! Faça outro quiz e a Lumi mostra quanto você melhorou."],
    "Lumi's tip of the day": ["L'astuce du jour de Lumi", "El consejo del día de Lumi", "Lumis Tipp des Tages", "A dica do dia da Lumi"],
    "Read the FAQ →": ["Lire la FAQ →", "Leer las preguntas →", "FAQ lesen →", "Ler as perguntas →"],
    "Your plan": ["Ton abonnement", "Tu plan", "Dein Tarif", "Seu plano"],
    "Free plan. Here is what you have left today:": ["Plan gratuit. Voici ce qu'il te reste aujourd'hui :", "Plan gratis. Esto es lo que te queda hoy:", "Kostenloser Tarif. Das hast du heute noch:", "Plano grátis. Veja o que resta hoje:"],
    "Uploads": ["Envois", "Subidas", "Uploads", "Envios"],
    "Log out": ["Se déconnecter", "Cerrar sesión", "Abmelden", "Sair"],
    "Delete my account": ["Supprimer mon compte", "Eliminar mi cuenta", "Konto löschen", "Excluir minha conta"],
    "Your last jobs": ["Tes dernières tâches", "Tus últimos trabajos", "Deine letzten Aufträge", "Suas últimas tarefas"],
    "Nothing yet. Try something!": ["Rien pour l'instant. Essaie quelque chose !", "Nada todavía. ¡Prueba algo!", "Noch nichts. Probier etwas aus!", "Nada ainda. Experimente algo!"],
    "Open": ["Ouvrir", "Abrir", "Öffnen", "Abrir"],
    "Go Premium": ["Passer Premium", "Hazte Premium", "Premium holen", "Seja Premium"],
    // "About you" (new members)
    "Welcome! Tell Lumi about you": ["Bienvenue ! Parle de toi à Lumi", "¡Bienvenido! Cuéntale a Lumi sobre ti", "Willkommen! Erzähl Lumi von dir", "Bem-vindo! Conte à Lumi sobre você"],
    "It takes 1 minute and helps Lumi make LumiLearn better for you. We never sell your answers.": ["Ça prend 1 minute et aide Lumi à améliorer LumiLearn pour toi. Nous ne vendons jamais tes réponses.", "Tarda 1 minuto y ayuda a Lumi a mejorar LumiLearn para ti. Nunca vendemos tus respuestas.", "Das dauert 1 Minute und hilft Lumi, LumiLearn für dich besser zu machen. Wir verkaufen deine Antworten nie.", "Leva 1 minuto e ajuda a Lumi a melhorar o LumiLearn para você. Nunca vendemos suas respostas."],
    "Full name": ["Nom complet", "Nombre completo", "Vollständiger Name", "Nome completo"],
    "First name and last name": ["Prénom et nom", "Nombre y apellido", "Vor- und Nachname", "Nome e sobrenome"],
    "Your age": ["Ton âge", "Tu edad", "Dein Alter", "Sua idade"],
    "Gender": ["Genre", "Género", "Geschlecht", "Gênero"],
    "Country where you live now": ["Pays où tu vis", "País donde vives", "Land, in dem du lebst", "País onde você mora"],
    "Country of birth": ["Pays de naissance", "País de nacimiento", "Geburtsland", "País de nascimento"],
    "Country of origin (nationality)": ["Pays d'origine (nationalité)", "País de origen (nacionalidad)", "Herkunftsland (Nationalität)", "País de origem (nacionalidade)"],
    "Your main language": ["Ta langue principale", "Tu idioma principal", "Deine Hauptsprache", "Seu idioma principal"],
    "I am a…": ["Je suis…", "Soy…", "Ich bin…", "Eu sou…"],
    "Highest level of study": ["Niveau d'études le plus élevé", "Nivel de estudios más alto", "Höchster Bildungsabschluss", "Maior nível de estudo"],
    "What do you study or work on?": ["Qu'étudies-tu ou sur quoi travailles-tu ?", "¿Qué estudias o en qué trabajas?", "Was studierst oder machst du beruflich?", "O que você estuda ou faz?"],
    "Why are you here?": ["Pourquoi es-tu ici ?", "¿Por qué estás aquí?", "Warum bist du hier?", "Por que você está aqui?"],
    "How did you hear about LumiLearn?": ["Comment as-tu connu LumiLearn ?", "¿Cómo conociste LumiLearn?", "Wie hast du von LumiLearn erfahren?", "Como conheceu o LumiLearn?"],
    "How long do you want to study each day?": ["Combien de temps veux-tu étudier par jour ?", "¿Cuánto tiempo quieres estudiar al día?", "Wie lange willst du täglich lernen?", "Quanto tempo quer estudar por dia?"],
    "Choose…": ["Choisir…", "Elegir…", "Auswählen…", "Escolher…"],
    "Prefer not to say": ["Je préfère ne pas répondre", "Prefiero no decirlo", "Keine Angabe", "Prefiro não dizer"],
    "Send me study tips and news by email (you can stop any time).": ["Envoie-moi des conseils et des nouvelles par e-mail (je peux arrêter à tout moment).", "Envíame consejos y novedades por correo (puedo parar cuando quiera).", "Schick mir Lerntipps und Neuigkeiten per E-Mail (jederzeit abbestellbar).", "Envie dicas e novidades por e-mail (posso parar quando quiser)."],
    "I am under 16 and a parent or guardian agrees that I use LumiLearn.": ["J'ai moins de 16 ans et un parent ou tuteur accepte que j'utilise LumiLearn.", "Tengo menos de 16 años y un padre o tutor acepta que use LumiLearn.", "Ich bin unter 16 und ein Elternteil oder Vormund ist einverstanden, dass ich LumiLearn nutze.", "Tenho menos de 16 anos e um responsável concorda que eu use o LumiLearn."],
    "Save and start learning": ["Enregistrer et commencer", "Guardar y empezar a aprender", "Speichern und loslegen", "Salvar e começar a aprender"],
  };
  // words with numbers inside: [pattern, [fr, es, de, pt]]
  const P = [
    [/^Hi (.+)!$/, ["Salut $1 !", "¡Hola $1!", "Hallo $1!", "Oi $1!"]],
    [/^Welcome back, (.+)!$/, ["Bon retour, $1 !", "¡Bienvenido de nuevo, $1!", "Willkommen zurück, $1!", "Bem-vindo de volta, $1!"]],
    [/^(\d+) of (\d+) uploads left today$/, ["Envois restants aujourd'hui : $1 sur $2", "Te quedan $1 de $2 subidas hoy", "Heute noch $1 von $2 Uploads", "Envios restantes hoje: $1 de $2"]],
    [/^Max (\d+) MB per file · (\d+) MB with Premium$/, ["Max $1 Mo par fichier · $2 Mo avec Premium", "Máx. $1 MB por archivo · $2 MB con Premium", "Max. $1 MB pro Datei · $2 MB mit Premium", "Máx. $1 MB por arquivo · $2 MB com Premium"]],
    [/^Free plan: up to (\d+) questions per file\. Premium: up to (\d+)\.$/, ["Plan gratuit : jusqu'à $1 questions par fichier. Premium : jusqu'à $2.", "Plan gratis: hasta $1 preguntas por archivo. Premium: hasta $2.", "Kostenlos: bis zu $1 Fragen pro Datei. Premium: bis zu $2.", "Plano grátis: até $1 perguntas por arquivo. Premium: até $2."]],
    [/^(\d+) uploads and (\d+) questions a day$/, ["$1 envois et $2 questions par jour", "$1 subidas y $2 preguntas al día", "$1 Uploads und $2 Fragen am Tag", "$1 envios e $2 perguntas por dia"]],
    [/^(\d+) course uploads a day$/, ["$1 envois de cours par jour", "$1 cursos subidos al día", "$1 Kurs-Uploads am Tag", "$1 envios de curso por dia"]],
    [/^(\d+) questions to Lumi a day$/, ["$1 questions à Lumi par jour", "$1 preguntas a Lumi al día", "$1 Fragen an Lumi am Tag", "$1 perguntas à Lumi por dia"]],
    [/^Files up to (\d+) MB$/, ["Fichiers jusqu'à $1 Mo", "Archivos de hasta $1 MB", "Dateien bis $1 MB", "Arquivos de até $1 MB"]],
    [/^(\d+) right$/, ["$1 bonne(s) réponse(s)", "$1 correcta(s)", "$1 richtig", "$1 certa(s)"]],
    [/^(\d+) wrong$/, ["$1 erreur(s)", "$1 error(es)", "$1 falsch", "$1 erro(s)"]],
    [/^Your average before this quiz: (\d+)%\.$/, ["Ta moyenne avant ce quiz : $1 %.", "Tu media antes de este quiz: $1 %.", "Dein Durchschnitt vor diesem Quiz: $1 %.", "Sua média antes deste quiz: $1%."]],
    [/^Your answer: (.+)$/, ["Ta réponse : $1", "Tu respuesta: $1", "Deine Antwort: $1", "Sua resposta: $1"]],
    [/^Right answer: (.+)$/, ["Bonne réponse : $1", "Respuesta correcta: $1", "Richtige Antwort: $1", "Resposta certa: $1"]],
    [/^Same score as last time \((\d+)%\)\. Keep going!$/, ["Même note que la dernière fois ($1 %). Continue !", "La misma nota que la última vez ($1 %). ¡Sigue así!", "Gleiches Ergebnis wie letztes Mal ($1 %). Weiter so!", "Mesma nota da última vez ($1%). Continue!"]],
    [/^(\d+) points lower than last time \((\d+)% → (\d+)%\)\. Lumi will bring the hard questions back\.$/, ["$1 points de moins que la dernière fois ($2 % → $3 %). Lumi va te reproposer les questions difficiles.", "$1 puntos menos que la última vez ($2 % → $3 %). Lumi te traerá otra vez las preguntas difíciles.", "$1 Punkte weniger als letztes Mal ($2 % → $3 %). Lumi bringt die schweren Fragen zurück.", "$1 pontos a menos que da última vez ($2% → $3%). A Lumi vai trazer as perguntas difíceis de volta."]],
    [/^Lumi will bring (\d+) cards? back tomorrow, just before you forget them\.$/, ["Lumi te reproposera $1 carte(s) demain, juste avant que tu oublies.", "Lumi te traerá $1 tarjeta(s) mañana, justo antes de que las olvides.", "Lumi bringt morgen $1 Karte(n) zurück, kurz bevor du sie vergisst.", "A Lumi vai trazer $1 cartão(ões) amanhã, logo antes de você esquecer."]],
    [/^(\d+)% right$/, ["$1 % juste", "$1 % correcto", "$1 % richtig", "$1% certo"]],
    [/^Question (\d+) of (\d+)$/, ["Question $1 sur $2", "Pregunta $1 de $2", "Frage $1 von $2", "Pergunta $1 de $2"]],
    [/^Your last quiz · (.+)$/, ["Ton dernier quiz · $1", "Tu último quiz · $1", "Dein letztes Quiz · $1", "Seu último quiz · $1"]],
    [/^You improved by (\d+) points! Last quiz (\d+)% → this quiz (\d+)%\.$/, ["Tu as progressé de $1 points ! Dernier quiz $2 % → ce quiz $3 %.", "¡Mejoraste $1 puntos! Último quiz $2 % → este quiz $3 %.", "Du hast dich um $1 Punkte verbessert! Letztes Quiz $2 % → dieses Quiz $3 %.", "Você melhorou $1 pontos! Último quiz $2% → este quiz $3%."]],
  ];
  const ORDER = ["fr", "es", "de", "pt"];
  let lang = localStorage.getItem("lumi-lang") || "en";
  if (!LANGS[lang]) lang = "en";
  const english = new WeakMap();                    // every text keeps its English words

  function translate(text) {
    const key = text.trim().replace(/\s+/g, " ");
    if (!key || lang === "en") return null;
    const i = ORDER.indexOf(lang);
    if (W[key]) return text.replace(text.trim(), W[key][i]);
    for (const [pattern, out] of P) if (pattern.test(key)) return text.replace(text.trim(), key.replace(pattern, out[i]));
    return null;
  }
  function doText(node) {
    if (!english.has(node)) english.set(node, node.nodeValue);
    const want = translate(english.get(node)) ?? english.get(node);
    if (node.nodeValue !== want) node.nodeValue = want;
  }
  function doAttrs(el) {
    for (const a of ["placeholder", "aria-label", "title"]) {
      if (!el.hasAttribute?.(a)) continue;
      const keep = "en" + a.replace("-", "");
      if (!el.dataset[keep]) el.dataset[keep] = el.getAttribute(a);
      const want = translate(el.dataset[keep]) ?? el.dataset[keep];
      if (el.getAttribute(a) !== want) el.setAttribute(a, want);
    }
  }
  // never translate the user's own course: questions, answers, chat
  const SKIP = "script, style, textarea, .bubble, .option, .question, .missed, .pastq > b, .topic, .file, [data-no-tr]";
  function walk(root) {
    if (root.nodeType === 3) { if (!root.parentElement?.closest(SKIP)) doText(root); return; }
    if (root.nodeType !== 1 || root.closest(SKIP)) return;
    doAttrs(root);
    root.querySelectorAll("[placeholder], [aria-label], [title]").forEach(doAttrs);
    const it = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    for (let n = it.nextNode(); n; n = it.nextNode()) if (!n.parentElement.closest(SKIP)) doText(n);
  }
  // when the app changes its own text, remember the new English words
  new MutationObserver(changes => {
    for (const c of changes) {
      if (c.type === "characterData") {
        const want = translate(english.get(c.target) || "") ?? english.get(c.target);
        if (c.target.nodeValue !== want) { english.set(c.target, c.target.nodeValue); doText(c.target); }
      } else c.addedNodes.forEach(walk);
    }
  }).observe(document.documentElement, { childList: true, subtree: true, characterData: true });

  function choose(code) {
    lang = code; localStorage.setItem("lumi-lang", code);
    document.documentElement.lang = code;
    walk(document.body);
    document.querySelectorAll(".langbtn b").forEach(b => { b.textContent = code.toUpperCase(); });
  }
  // the globe button, next to "Log in" at the top right
  function picker() {
    const place = document.querySelector(".top .in");
    if (!place || place.querySelector(".lang")) return;
    const box = make("div", null, { className: "lang" });
    const btn = make("button", null, { type: "button", className: "langbtn", ariaLabel: "Language",
                                       ariaHasPopup: "true", ariaExpanded: "false" });
    btn.append(ic("world"), make("b", lang.toUpperCase()));
    const menu = make("div", null, { className: "langmenu", role: "menu", hidden: true });
    for (const [code, name] of Object.entries(LANGS)) {
      const item = make("button", name, { type: "button", role: "menuitem" });
      item.dataset.noTr = "1";
      item.onclick = () => { choose(code); menu.hidden = true; btn.ariaExpanded = "false"; };
      menu.append(item);
    }
    btn.onclick = e => { e.stopPropagation(); menu.hidden = !menu.hidden; btn.ariaExpanded = String(!menu.hidden); };
    document.addEventListener("click", () => { menu.hidden = true; btn.ariaExpanded = "false"; });
    box.append(btn, menu);
    place.insertBefore(box, document.getElementById("person"));
  }
  document.addEventListener("DOMContentLoaded", () => { picker(); choose(lang); });
})();
