import React from 'react';
import { GlobeAltIcon, MagnifyingGlassIcon, CodeBracketIcon, CpuChipIcon } from '@heroicons/react/24/outline';

const AboutPage = () => {
  const technologies = [
    {
      category: "Frontend",
      items: ["React", "Leaflet", "Tailwind CSS", "React Query"]
    },
    {
      category: "Backend", 
      items: ["Django", "Django REST Framework", "PostGIS", "Celery"]
    },
    {
      category: "Database",
      items: ["PostgreSQL", "PostGIS", "Elasticsearch", "Redis"]
    },
    {
      category: "Infrastructure",
      items: ["Docker", "Docker Compose", "Nginx", "Python"]
    }
  ];

  const features = [
    {
      icon: MagnifyingGlassIcon,
      title: "Advanced Search",
      description: "Powerful full-text search with faceted filtering, spatial queries, and temporal range selection."
    },
    {
      icon: GlobeAltIcon,
      title: "Geospatial Focus",
      description: "Built specifically for geospatial data with native support for spatial queries and map-based visualization."
    },
    {
      icon: CodeBracketIcon,
      title: "Standards Compliant",
      description: "Follows industry standards like OGC (Open Geospatial Consortium) standards for metadata structure and interoperability."
    },
    {
      icon: CpuChipIcon,
      title: "Scalable Architecture",
      description: "Modern microservices architecture designed to handle millions of datasets with high performance."
    }
  ];

  return (
    <main className="min-h-screen" style={{ backgroundColor: 'var(--brand-bg)', color: 'var(--brand-fg)' }}>
      {/* Hero Section */}
      <header style={{ background: 'var(--gradient-subtle)', color: 'var(--brand-fg)' }} role="banner">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-20">
          <div className="text-center">
            <GlobeAltIcon className="h-16 w-16 mx-auto mb-6" style={{ color: 'var(--brand-accent-1)' }} aria-hidden="true" />
            <h1 className="text-4xl md:text-6xl font-primary font-medium mb-6" style={{ color: 'var(--brand-fg)' }}>
              About What's Where
            </h1>
            <p className="text-xl md:text-2xl font-secondary max-w-3xl mx-auto" style={{ color: 'var(--brand-fg-muted)' }}>
              A modern, scalable platform for discovering and accessing geospatial datasets
              from organisations worldwide.
            </p>
          </div>
        </div>
      </header>

      {/* Mission Section */}
      <section className="py-20" aria-labelledby="mission-heading">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <header className="text-center mb-16">
            <h2 id="mission-heading" className="text-3xl font-primary font-medium mb-6" style={{ color: 'var(--brand-fg)' }}>Our Mission</h2>
            <p className="text-xl font-secondary max-w-4xl mx-auto leading-relaxed" style={{ color: 'var(--brand-fg-muted)' }}>
              To democratise access to geospatial data by providing a unified platform that makes
              it easy to discover, explore, and access high-quality geographic datasets from
              multiple sources.
            </p>
          </header>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-12 items-center">
            <article>
              <h3 className="text-2xl font-primary font-medium mb-6" style={{ color: 'var(--brand-fg)' }}>Why We Built This Platform</h3>
              <div className="space-y-4 font-secondary" style={{ color: 'var(--brand-fg-muted)' }}>
                <p>
                  Geospatial data is scattered across countless organisations, agencies, and
                  platforms, each with their own access methods, metadata formats, and discovery
                  mechanisms.
                </p>
                <p>
                  Our platform solves this problem by harvesting metadata from multiple sources,
                  normalising it to common standards, and providing a unified search interface
                  that makes data discovery intuitive and efficient.
                </p>
              </div>
            </article>
            <aside className="rounded-lg shadow-brand p-8" style={{
              backgroundColor: 'var(--brand-bg-elevated)',
              border: '1px solid rgba(232, 232, 232, 0.1)'
            }} aria-labelledby="platform-stats-heading">
              <h4 id="platform-stats-heading" className="text-lg font-primary font-medium mb-4" style={{ color: 'var(--brand-fg)' }}>Platform Statistics</h4>
              <dl className="space-y-4">
                <div className="flex justify-between">
                  <dt className="font-secondary" style={{ color: 'var(--brand-fg-muted)' }}>Data Sources Connected</dt>
                  <dd className="font-semibold font-secondary" style={{ color: 'var(--brand-accent-1)' }}>12+</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="font-secondary" style={{ color: 'var(--brand-fg-muted)' }}>Datasets Indexed</dt>
                  <dd className="font-semibold font-secondary" style={{ color: 'var(--brand-accent-2)' }}>2.5M+</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="font-secondary" style={{ color: 'var(--brand-fg-muted)' }}>Data Formats Supported</dt>
                  <dd className="font-semibold font-secondary" style={{ color: 'var(--brand-accent-3)' }}>50+</dd>
                </div>
              </dl>
            </aside>
          </div>
        </div>
      </section>

      {/* Features Section */}
      <section className="py-20" style={{ backgroundColor: 'var(--brand-bg)' }} aria-labelledby="features-heading">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <header className="text-center mb-16">
            <h2 id="features-heading" className="text-3xl font-primary font-medium mb-4" style={{ color: 'var(--brand-fg)' }}>Platform Features</h2>
            <p className="text-xl font-secondary max-w-2xl mx-auto" style={{ color: 'var(--brand-fg-muted)' }}>
              Built with modern technology and best practices to provide a superior
              data discovery experience.
            </p>
          </header>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
            {features.map((feature, index) => (
              <article key={index} className="flex items-start p-6 rounded-lg card-hover" style={{
                backgroundColor: 'var(--brand-bg)',
                border: '1px solid rgba(232, 232, 232, 0.1)'
              }}>
                <feature.icon className="h-8 w-8 mr-4 flex-shrink-0 mt-1" style={{
                  color: index % 3 === 0 ? 'var(--brand-accent-1)' :
                         index % 3 === 1 ? 'var(--brand-accent-2)' : 'var(--brand-accent-3)'
                }} aria-hidden="true" />
                <div>
                  <h3 className="text-xl font-primary font-medium mb-3" style={{ color: 'var(--brand-fg)' }}>
                    {feature.title}
                  </h3>
                  <p className="font-secondary" style={{ color: 'var(--brand-fg-muted)' }}>
                    {feature.description}
                  </p>
                </div>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* Technology Stack */}
      <section className="py-20" style={{ backgroundColor: 'var(--brand-bg)' }} aria-labelledby="technology-heading">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <header className="text-center mb-16">
            <h2 id="technology-heading" className="text-3xl font-primary font-medium mb-4" style={{ color: 'var(--brand-fg)' }}>Technology Stack</h2>
            <p className="text-xl font-secondary max-w-2xl mx-auto" style={{ color: 'var(--brand-fg-muted)' }}>
              Built with modern, proven technologies optimised for geospatial data and
              high-performance search capabilities.
            </p>
          </header>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-8">
            {technologies.map((tech, index) => (
              <article key={index} className="rounded-lg shadow-brand p-6 card-hover" style={{
                backgroundColor: 'var(--brand-bg)',
                border: '1px solid rgba(232, 232, 232, 0.1)'
              }}>
                <h3 className="text-lg font-primary font-medium mb-4 text-center" style={{
                  color: index % 3 === 0 ? 'var(--brand-accent-1)' :
                         index % 3 === 1 ? 'var(--brand-accent-2)' : 'var(--brand-accent-3)'
                }}>
                  {tech.category}
                </h3>
                <ul className="space-y-2">
                  {tech.items.map((item, itemIndex) => (
                    <li key={itemIndex} className="font-secondary text-center text-sm" style={{ color: 'var(--brand-fg-muted)' }}>
                      {item}
                    </li>
                  ))}
                </ul>
              </article>
            ))}
          </div>
        </div>
      </section>
    </main>
  );
};

export default AboutPage;