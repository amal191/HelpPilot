# UniPilot demo walkthrough

This is a guided, reproducible live demo. It uses fictional student data and the
included recursion lesson. Allow about 4–6 minutes after setup.

## Prepare

Follow the [README](../README.md#quick-start) to install dependencies and configure
Groq. Run the app from the repository root. The first indexing run may take longer.

## 1. Open the learning hub

Choose a demo student in the sidebar. Show the enrolled courses and the practice
metrics. A new student may have no completed quizzes yet.

## 2. Start the Learning Journey

1. Open **Learning Journey**.
2. Upload **docs/demo_lesson.txt** or select **Use sample lesson**.
3. Select **Analyze selected section** to produce a summary and concepts.
4. Select **Next · Tutor**, choose a language and select **Get tutor explanation**.
5. Select **Next · Practice** and **Generate practice quiz**.
6. Answer the questions and select **Grade answers**. The submitted attempt is
   locked for review. Use **Generate recommended practice** for a follow-up.

## 3. Collaborate

1. Select **Next · Study room**, then **Create study room for this topic**.
2. Draw on the board and select **Share board** to publish the drawing to the room.
3. Select **Capture for tutor**, enter a question in **Ask the AI tutor**, and
   submit it. The captured image is sent to Groq with that question.
4. For a two-person demo, open a second browser session, choose **AI Study Room**,
   select **Join a room**, and enter the displayed room code. Both sessions must
   connect to the same running app.

## 4. Show progress

Return to **Learning hub**. The completed attempt contributes to the selected
student's lifetime practice metrics. Open **Recent learning activity** for the
recorded events.

## If the live AI is unavailable

The hub, sample lesson, room creation and manual drawing can still be shown locally.
AI analysis, tutoring, quiz generation, speech and image interpretation require
available Groq access. Existing evaluation results are summarized in
[LEARNING_EVALUATION.md](../LEARNING_EVALUATION.md).

## Presenter notes

- Explain that the student records and handbook are fictional.
- Show the connection between a lecture, a tutor explanation, a graded attempt
  and a shared board.
- Tunisian Arabic and handwriting interpretation are best effort. Real handwriting
  has not yet been evaluated with a labeled sample set.
- This walkthrough is a demo guide, not a recorded video.
