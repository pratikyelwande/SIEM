import { Link } from "react-router-dom";
import Loader from "./Loader";
import Button1 from "./Button1";
import { useState, useEffect } from "react";

const LandingPage = () => {
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // Simulate a loading delay
    const timer = setTimeout(() => {
      setLoading(false);
    }, 2000);

    return () => clearTimeout(timer);
  }, []);

  if (loading) {
    return <Loader />;
  }

  return (
    <div className="flex flex-col items-center justify-center min-h-screen bg-gray-900 text-white">
      {/* Hero Section */}
      <section className="text-center py-20">
        <h1 className="text-4xl font-bold text-align-center mb-4 text-shadow-fuchsia-400">
          SEIM
        </h1>
        <h2 className="text-2xl font-medium text-cyan-400">
          {" "}
          Security Information and Event Management
        </h2>
        <h1 className="text-4xl font-bold mb-4">
          Powerful Security & Compliance
        </h1>
        <p className="text-lg text-gray-300 mb-6">
          The leading vulnerability assessment tool for professionals.
        </p>
        <Link to="/signup">
          <Button1 />
        </Link>
      </section>

      {/* Features Section */}
      <section className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-8 max-w-6xl shadow-lg mx-auto py-12 px-6">
        {[
          {
            title: "Vulnerability Detection",
            description: "Identify security risks with advanced scanning.",
          },
          {
            title: "Automated Compliance",
            description: "Meet industry standards with ease.",
          },
          {
            title: "Real-time Reporting",
            description: "Get insights into your security posture instantly.",
          },
          {
            title: "Port Scanning",
            description:
              "Open ports can indicate active services that might be exploited if vulnerabilities exist.",
          },
        ].map((item, index) => (
          <div
            key={index}
            className="relative overflow-hidden bg-gray-900 p-6 text-center shadow-lg transition-all duration-300 hover:scale-[1.05] hover:shadow-xl hover:bg-gray-800"
          >
            {/* Gradient Border Effect */}
            <div className="absolute inset-0 bg-gradient-to-br from-blue-500 to-purple-500 opacity-10"></div>

            {/* Content */}
            <div className="relative z-10">
              <h2 className="text-xl font-semibold text-white">{item.title}</h2>
              <p className="text-gray-400 mt-2">{item.description}</p>
            </div>
          </div>
        ))}
      </section>

      {/* About Section */}
      <section className="max-w-3xl text-center py-10">
        <h2 className="text-2xl font-semibold">About Our Platform</h2>
        <p className="text-gray-400 mt-4">
          We provide cutting-edge vulnerability assessment tools to protect
          organizations from cyber threats. Built for security professionals.
        </p>
      </section>

      {/* Footer */}
      <footer className="w-full py-6 bg-gray-800 text-center">
        <p className="text-gray-400">
          © 2025 Security Pro. All Rights Reserved.
        </p>
      </footer>
    </div>
  );
};

export default LandingPage;
