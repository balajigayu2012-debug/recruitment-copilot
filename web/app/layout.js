export const metadata = { title: "AI Requirement Copilot" };

export default function Layout({ children }) {
  return (
    <html lang="en">
      <body style={{ fontFamily: "system-ui", maxWidth: 800, margin: "0 auto", padding: 16, colorScheme: "light dark" }}>
        {children}
      </body>
    </html>
  );
}
