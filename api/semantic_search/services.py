"""
Semantic enrichment and embedding services for geospatial data discovery
"""
import json
import hashlib
import time
from typing import Dict, List, Optional, Tuple, Any
from decimal import Decimal
import logging

from django.conf import settings
from django.utils import timezone
from datasets.models import Dataset
from .models import ThematicEnrichment, DatasetEmbedding, GeospatialThesaurus

# Optional imports with graceful fallbacks
try:
    import anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False

try:
    import openai
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False

try:
    import voyageai
    VOYAGE_AVAILABLE = True
except ImportError:
    VOYAGE_AVAILABLE = False

try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False

logger = logging.getLogger(__name__)


class LLMSemanticEnrichment:
    """
    LLM-based semantic enrichment of geospatial dataset metadata
    """
    
    def __init__(self, api_key: Optional[str] = None, model: str = 'claude-3-haiku'):
        self.model = model
        self.api_key = api_key
        
        # Initialize clients
        if ANTHROPIC_AVAILABLE and (model.startswith('claude') or not api_key):
            self.client = anthropic.Anthropic(api_key=api_key or getattr(settings, 'ANTHROPIC_API_KEY', None))
        elif OPENAI_AVAILABLE:
            self.client = openai.OpenAI(api_key=api_key or getattr(settings, 'OPENAI_API_KEY', None))
        else:
            raise ValueError("No LLM client available. Install anthropic or openai packages.")
    
    def enrich_dataset_metadata(self, dataset: Dataset, enrichment_types: List[str] = None) -> Dict[str, ThematicEnrichment]:
        """
        Enrich a dataset with LLM-generated thematic metadata
        
        Args:
            dataset: Dataset to enrich
            enrichment_types: List of enrichment types to perform
            
        Returns:
            Dictionary of enrichment type -> ThematicEnrichment object
        """
        if enrichment_types is None:
            enrichment_types = ['themes_extraction', 'semantic_tags', 'domain_mapping']
        
        results = {}
        
        for enrichment_type in enrichment_types:
            try:
                enrichment = self._perform_enrichment(dataset, enrichment_type)
                if enrichment:
                    results[enrichment_type] = enrichment
                    logger.info(f"Completed {enrichment_type} for dataset {dataset.id}")
            except Exception as e:
                logger.error(f"Error in {enrichment_type} for dataset {dataset.id}: {e}")
                continue
        
        return results
    
    def _perform_enrichment(self, dataset: Dataset, enrichment_type: str) -> Optional[ThematicEnrichment]:
        """Perform a specific type of enrichment"""
        
        # Prepare input metadata
        input_metadata = self._prepare_metadata_for_llm(dataset)
        input_hash = hashlib.sha256(json.dumps(input_metadata, sort_keys=True).encode()).hexdigest()
        
        # Check if enrichment already exists and is current
        existing = ThematicEnrichment.objects.filter(
            dataset=dataset,
            enrichment_type=enrichment_type,
            llm_model=self.model,
            input_hash=input_hash
        ).first()
        
        if existing:
            logger.debug(f"Enrichment {enrichment_type} already exists for dataset {dataset.id}")
            return existing
        
        # Generate prompt based on enrichment type
        prompt = self._generate_prompt(input_metadata, enrichment_type)
        
        # Call LLM
        start_time = time.time()
        llm_response = self._call_llm(prompt)
        processing_time = int((time.time() - start_time) * 1000)
        
        if not llm_response:
            return None
        
        # Parse response
        parsed_response = self._parse_llm_response(llm_response['content'], enrichment_type)
        
        # Create enrichment record
        enrichment = ThematicEnrichment.objects.create(
            dataset=dataset,
            enrichment_type=enrichment_type,
            llm_model=self.model,
            input_metadata=input_metadata,
            input_hash=input_hash,
            extracted_themes=parsed_response.get('themes', []),
            semantic_tags=parsed_response.get('semantic_tags', []),
            domain_categories=parsed_response.get('domain_categories', []),
            hierarchical_relationships=parsed_response.get('hierarchical_relationships', {}),
            confidence_scores=parsed_response.get('confidence_scores', {}),
            llm_reasoning=parsed_response.get('reasoning', ''),
            processing_tokens=llm_response.get('tokens', 0),
            processing_cost_usd=llm_response.get('cost', 0),
            processing_time_ms=processing_time
        )
        
        return enrichment
    
    def _prepare_metadata_for_llm(self, dataset: Dataset) -> Dict[str, Any]:
        """Prepare dataset metadata for LLM processing"""
        return {
            'title': dataset.title,
            'description': dataset.description,
            'keywords': dataset.keywords or [],
            'existing_themes': dataset.themes or [],
            'existing_feature_types': dataset.feature_types or [],
            'existing_topic_categories': dataset.topic_categories or [],
            'data_type': dataset.data_type,
            'vector_type': dataset.vector_type,
            'data_source': dataset.data_source.name,
            'purpose': dataset.purpose,
            'lineage_statement': dataset.lineage_statement,
            'platform': dataset.platform,
            'instruments': dataset.instruments or [],
            'contact_organisation': dataset.contact_organisation,
            'temporal_coverage': {
                'start': dataset.temporal_start.isoformat() if dataset.temporal_start else None,
                'end': dataset.temporal_end.isoformat() if dataset.temporal_end else None,
            },
            'spatial_coverage': {
                'bbox': [dataset.bbox_west, dataset.bbox_south, dataset.bbox_east, dataset.bbox_north] 
                       if all([dataset.bbox_west, dataset.bbox_south, dataset.bbox_east, dataset.bbox_north]) else None,
            }
        }
    
    def _generate_prompt(self, metadata: Dict[str, Any], enrichment_type: str) -> str:
        """Generate LLM prompt for specific enrichment type"""
        
        base_context = f"""
You are an expert geospatial data analyst tasked with analyzing dataset metadata to extract comprehensive thematic information.

Dataset Information:
- Title: {metadata['title']}
- Description: {metadata['description']}
- Data Type: {metadata['data_type']}
- Data Source: {metadata['data_source']}
- Keywords: {', '.join(metadata.get('keywords', []))}
- Purpose: {metadata.get('purpose', 'Not specified')}
- Platform/Instrument: {metadata.get('platform', '')}/{', '.join(metadata.get('instruments', []))}

Existing Classification:
- Themes: {', '.join(metadata.get('existing_themes', []))}
- Feature Types: {', '.join(metadata.get('existing_feature_types', []))}
- Topic Categories: {', '.join(metadata.get('existing_topic_categories', []))}
"""

        if enrichment_type == 'themes_extraction':
            return base_context + """
Your task: Extract comprehensive thematic categories that describe what this dataset contains or represents.

Consider multiple dimensions:
1. SUBJECT THEMES: What the data is about (e.g., "Climate", "Urban Planning", "Natural Hazards")
2. FEATURE THEMES: What geographic features are included (e.g., "Buildings", "Roads", "Vegetation")  
3. DOMAIN THEMES: What professional/academic domains use this (e.g., "Environmental Science", "Urban Planning")
4. APPLICATION THEMES: What the data is used for (e.g., "Risk Assessment", "Navigation", "Conservation")

Respond in JSON format:
{
  "themes": ["theme1", "theme2", ...],
  "confidence_scores": {"theme1": 0.95, "theme2": 0.87, ...},
  "reasoning": "Explanation of your analysis"
}

Extract 3-10 themes, focusing on the most relevant and discoverable terms a user might search for.
"""

        elif enrichment_type == 'semantic_tags':
            return base_context + """
Your task: Generate semantic tags that improve discoverability and searchability.

Consider:
1. SEARCH TERMS: What would users type to find this data? 
2. SYNONYMS: Alternative ways to describe the same concepts
3. RELATED CONCEPTS: Adjacent/connected themes that might lead users here
4. PROFESSIONAL TERMINOLOGY: Domain-specific terms experts would use
5. COMMON LANGUAGE: How non-experts might describe this data

Focus on terms that bridge the gap between:
- Technical terminology and common language
- Formal classifications and user search behavior
- Specific features and general concepts

Respond in JSON format:
{
  "semantic_tags": ["tag1", "tag2", ...],
  "confidence_scores": {"tag1": 0.92, "tag2": 0.88, ...},
  "reasoning": "Explanation of tag selection strategy"
}

Generate 5-15 semantic tags prioritizing discoverability.
"""

        elif enrichment_type == 'domain_mapping':
            return base_context + """
Your task: Map this dataset to professional domains, disciplines, and use cases.

Consider:
1. ACADEMIC DISCIPLINES: Which fields of study would use this data?
2. PROFESSIONAL SECTORS: What industries or professions need this?
3. GOVERNMENT DOMAINS: Which public sector areas are relevant?
4. APPLICATION AREAS: What specific use cases does this enable?
5. CROSS-DOMAIN APPLICATIONS: How might this be used across different fields?

Think about:
- Primary domains (main intended use)
- Secondary domains (valuable cross-applications)
- Emerging applications (new ways this data is being used)

Respond in JSON format:
{
  "domain_categories": ["domain1", "domain2", ...],
  "hierarchical_relationships": {
    "primary_domains": ["domain1", "domain2"],
    "secondary_domains": ["domain3", "domain4"],
    "application_areas": ["use_case1", "use_case2"]
  },
  "confidence_scores": {"domain1": 0.90, "domain2": 0.85, ...},
  "reasoning": "Explanation of domain mapping logic"
}

Focus on 3-8 domain categories that accurately represent who would use this data and how.
"""

        else:
            return base_context + f"""
Your task: Perform {enrichment_type} analysis on this geospatial dataset.
Please analyze the metadata and provide relevant insights in JSON format.
"""

    def _call_llm(self, prompt: str) -> Optional[Dict[str, Any]]:
        """Call the LLM with the prompt"""
        
        try:
            if self.model.startswith('claude'):
                response = self.client.messages.create(
                    model=self.model,
                    max_tokens=2000,
                    temperature=0.1,
                    messages=[{"role": "user", "content": prompt}]
                )
                
                return {
                    'content': response.content[0].text,
                    'tokens': response.usage.input_tokens + response.usage.output_tokens,
                    'cost': self._calculate_anthropic_cost(response.usage, self.model)
                }
                
            elif self.model.startswith('gpt'):
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[{"role": "user", "content": prompt}],
                    max_tokens=2000,
                    temperature=0.1
                )
                
                return {
                    'content': response.choices[0].message.content,
                    'tokens': response.usage.total_tokens,
                    'cost': self._calculate_openai_cost(response.usage, self.model)
                }
                
        except Exception as e:
            logger.error(f"LLM API call failed: {e}")
            return None
    
    def _parse_llm_response(self, content: str, enrichment_type: str) -> Dict[str, Any]:
        """Parse LLM response into structured data"""
        try:
            # Try to extract JSON from the response
            content = content.strip()
            
            # Find JSON block
            if '```json' in content:
                start = content.find('```json') + 7
                end = content.find('```', start)
                json_content = content[start:end].strip()
            elif content.startswith('{') and content.endswith('}'):
                json_content = content
            else:
                # Try to find JSON-like structure
                start = content.find('{')
                end = content.rfind('}') + 1
                if start >= 0 and end > start:
                    json_content = content[start:end]
                else:
                    logger.error(f"Could not extract JSON from LLM response: {content[:200]}...")
                    return {}
            
            parsed = json.loads(json_content)
            
            # Validate and clean the response
            return self._validate_parsed_response(parsed, enrichment_type)
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse LLM JSON response: {e}")
            logger.error(f"Content: {content[:500]}...")
            return {}
    
    def _validate_parsed_response(self, parsed: Dict[str, Any], enrichment_type: str) -> Dict[str, Any]:
        """Validate and clean parsed LLM response"""
        validated = {}
        
        # Clean and validate arrays
        for field in ['themes', 'semantic_tags', 'domain_categories']:
            if field in parsed and isinstance(parsed[field], list):
                # Clean strings and remove duplicates
                cleaned = []
                seen = set()
                for item in parsed[field]:
                    if isinstance(item, str) and item.strip():
                        clean_item = item.strip()
                        if clean_item.lower() not in seen:
                            seen.add(clean_item.lower())
                            cleaned.append(clean_item)
                validated[field] = cleaned[:20]  # Limit to 20 items
        
        # Validate confidence scores
        if 'confidence_scores' in parsed and isinstance(parsed['confidence_scores'], dict):
            validated['confidence_scores'] = {
                k: min(max(float(v), 0.0), 1.0)  # Clamp between 0 and 1
                for k, v in parsed['confidence_scores'].items()
                if isinstance(v, (int, float))
            }
        
        # Validate hierarchical relationships
        if 'hierarchical_relationships' in parsed and isinstance(parsed['hierarchical_relationships'], dict):
            validated['hierarchical_relationships'] = parsed['hierarchical_relationships']
        
        # Validate reasoning
        if 'reasoning' in parsed and isinstance(parsed['reasoning'], str):
            validated['reasoning'] = parsed['reasoning'][:1000]  # Limit length
        
        return validated
    
    def _calculate_anthropic_cost(self, usage, model: str) -> Decimal:
        """Calculate cost for Anthropic API call"""
        # Pricing as of 2025 (may need updates)
        pricing = {
            'claude-3-5-sonnet': {'input': 0.003, 'output': 0.015},  # per 1K tokens
            'claude-3-haiku': {'input': 0.00025, 'output': 0.00125},
        }
        
        if model in pricing:
            input_cost = (usage.input_tokens / 1000) * pricing[model]['input']
            output_cost = (usage.output_tokens / 1000) * pricing[model]['output']
            return Decimal(str(input_cost + output_cost))
        
        return Decimal('0')
    
    def _calculate_openai_cost(self, usage, model: str) -> Decimal:
        """Calculate cost for OpenAI API call"""
        # Pricing as of 2025 (may need updates)
        pricing = {
            'gpt-4o': {'input': 0.0025, 'output': 0.01},  # per 1K tokens
            'gpt-4o-mini': {'input': 0.00015, 'output': 0.0006},
        }
        
        if model in pricing:
            # OpenAI usage might not have separate input/output tokens
            if hasattr(usage, 'prompt_tokens'):
                input_cost = (usage.prompt_tokens / 1000) * pricing[model]['input']
                output_cost = (usage.completion_tokens / 1000) * pricing[model]['output']
            else:
                # Estimate 70% input, 30% output
                input_tokens = int(usage.total_tokens * 0.7)
                output_tokens = int(usage.total_tokens * 0.3)
                input_cost = (input_tokens / 1000) * pricing[model]['input']
                output_cost = (output_tokens / 1000) * pricing[model]['output']
            
            return Decimal(str(input_cost + output_cost))
        
        return Decimal('0')


class EmbeddingService:
    """
    Service for generating and managing dataset embeddings
    """
    
    def __init__(self, api_key: Optional[str] = None, model: str = 'voyage-3-large'):
        self.model = model
        self.api_key = api_key
        
        # Initialize embedding client
        if model.startswith('voyage') and VOYAGE_AVAILABLE:
            self.client = voyageai.Client(api_key=api_key or getattr(settings, 'VOYAGE_API_KEY', None))
        elif model.startswith('text-embedding') and OPENAI_AVAILABLE:
            self.client = openai.OpenAI(api_key=api_key or getattr(settings, 'OPENAI_API_KEY', None))
        else:
            raise ValueError(f"Unsupported embedding model: {model}")
    
    def generate_dataset_embedding(self, dataset: Dataset, embedding_type: str = 'full_metadata') -> Optional[DatasetEmbedding]:
        """
        Generate embedding for a dataset
        
        Args:
            dataset: Dataset to embed
            embedding_type: Type of embedding to generate
            
        Returns:
            DatasetEmbedding object or None if failed
        """
        
        # Prepare text for embedding
        source_text = self._prepare_text_for_embedding(dataset, embedding_type)
        source_hash = hashlib.sha256(source_text.encode()).hexdigest()
        
        # Check if embedding already exists
        existing = DatasetEmbedding.objects.filter(
            dataset=dataset,
            embedding_type=embedding_type,
            embedding_model=self.model,
            source_text_hash=source_hash
        ).first()
        
        if existing:
            logger.debug(f"Embedding already exists for dataset {dataset.id}")
            return existing
        
        # Generate embedding
        start_time = time.time()
        embedding_vector = self._generate_embedding(source_text)
        processing_time = int((time.time() - start_time) * 1000)
        
        if embedding_vector is None:
            return None
        
        # Create embedding record
        embedding_obj = DatasetEmbedding.objects.create(
            dataset=dataset,
            embedding_model=self.model,
            embedding_type=embedding_type,
            embedding=embedding_vector,
            embedding_dimension=len(embedding_vector),
            source_text=source_text,
            source_text_hash=source_hash,
            processing_time_ms=processing_time
        )
        
        logger.info(f"Generated {embedding_type} embedding for dataset {dataset.id}")
        return embedding_obj
    
    def _prepare_text_for_embedding(self, dataset: Dataset, embedding_type: str) -> str:
        """Prepare text content for embedding based on type"""
        
        if embedding_type == 'title_description':
            return f"{dataset.title}\n\n{dataset.description}"
        
        elif embedding_type == 'thematic_only':
            parts = []
            if dataset.themes:
                parts.append(f"Themes: {', '.join(dataset.themes)}")
            if dataset.feature_types:
                parts.append(f"Features: {', '.join(dataset.feature_types)}")
            if dataset.topic_categories:
                parts.append(f"Topics: {', '.join(dataset.topic_categories)}")
            if dataset.semantic_tags:
                parts.append(f"Tags: {', '.join(dataset.semantic_tags)}")
            return '\n'.join(parts)
        
        elif embedding_type == 'full_metadata':
            parts = [
                f"Title: {dataset.title}",
                f"Description: {dataset.description}",
            ]
            
            if dataset.keywords:
                parts.append(f"Keywords: {', '.join(dataset.keywords)}")
            if dataset.themes:
                parts.append(f"Themes: {', '.join(dataset.themes)}")
            if dataset.feature_types:
                parts.append(f"Feature Types: {', '.join(dataset.feature_types)}")
            if dataset.topic_categories:
                parts.append(f"Topic Categories: {', '.join(dataset.topic_categories)}")
            if dataset.semantic_tags:
                parts.append(f"Semantic Tags: {', '.join(dataset.semantic_tags)}")
            if dataset.purpose:
                parts.append(f"Purpose: {dataset.purpose}")
            if dataset.lineage_statement:
                parts.append(f"Lineage: {dataset.lineage_statement}")
            if dataset.platform:
                parts.append(f"Platform: {dataset.platform}")
            if dataset.instruments:
                parts.append(f"Instruments: {', '.join(dataset.instruments)}")
            
            return '\n'.join(parts)
        
        elif embedding_type == 'contextual':
            # Enhanced contextual embedding following Anthropic's research
            context_parts = [
                f"Dataset: {dataset.title}",
                f"Source: {dataset.data_source.name}",
                f"Type: {dataset.data_type}",
                f"Description: {dataset.description}",
            ]
            
            # Add thematic context
            if dataset.themes or dataset.feature_types:
                thematic_context = []
                if dataset.themes:
                    thematic_context.extend(dataset.themes)
                if dataset.feature_types:
                    thematic_context.extend(dataset.feature_types)
                context_parts.append(f"Contains data about: {', '.join(thematic_context)}")
            
            # Add spatial context
            bbox = dataset.bbox  # This uses the new bbox property
            if bbox and len(bbox) == 4 and all(coord is not None for coord in bbox):
                west, south, east, north = bbox
                context_parts.append(f"Geographic coverage: {west:.2f},{south:.2f} to {east:.2f},{north:.2f}")
            elif hasattr(dataset, 'coverage') and dataset.coverage and dataset.coverage.bbox:
                # Fallback to coverage.bbox if available
                bbox_geom = dataset.coverage.bbox
                extent = bbox_geom.extent  # Returns (xmin, ymin, xmax, ymax)
                west, south, east, north = extent[0], extent[1], extent[2], extent[3]
                if all(coord is not None for coord in [west, south, east, north]):
                    context_parts.append(f"Geographic coverage: {west:.2f},{south:.2f} to {east:.2f},{north:.2f}")
            
            return '\n'.join(context_parts)
        
        else:
            return f"{dataset.title}\n{dataset.description}"
    
    def _generate_embedding(self, text: str) -> Optional[List[float]]:
        """Generate embedding vector for text"""
        
        try:
            if self.model.startswith('voyage'):
                response = self.client.embed(
                    texts=[text],
                    model=self.model
                )
                return response.embeddings[0]
                
            elif self.model.startswith('text-embedding'):
                response = self.client.embeddings.create(
                    input=text,
                    model=self.model
                )
                return response.data[0].embedding
                
        except Exception as e:
            logger.error(f"Embedding generation failed: {e}")
            return None