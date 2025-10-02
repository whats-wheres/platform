import React, { useState, useCallback, useEffect } from 'react';
import PropTypes from 'prop-types';
import Slider from 'rc-slider';
import 'rc-slider/assets/index.css';

const TemporalSlider = ({
  startYear,
  endYear,
  defaultStartYear,
  defaultEndYear,
  onChange,
  className = '',
  disabled = false
}) => {
  const [localValues, setLocalValues] = useState([
    defaultStartYear || startYear,
    defaultEndYear || endYear
  ]);

  // Update local values when external props change
  useEffect(() => {
    setLocalValues([
      defaultStartYear || startYear,
      defaultEndYear || endYear
    ]);
  }, [defaultStartYear, defaultEndYear, startYear, endYear]);

  const handleSliderChange = useCallback((values) => {
    setLocalValues(values);
  }, []);

  const handleSliderAfterChange = useCallback((values) => {
    if (onChange) {
      onChange({
        temporal_start: values[0],
        temporal_end: values[1]
      });
    }
  }, [onChange]);

  const currentYear = new Date().getFullYear();
  const minYear = startYear || 1950;
  const maxYear = endYear || currentYear;

  const handleClear = useCallback(() => {
    const newValues = [minYear, maxYear];
    setLocalValues(newValues);
    if (onChange) {
      onChange({
        temporal_start: minYear,
        temporal_end: maxYear
      });
    }
  }, [minYear, maxYear, onChange]);

  const handlePreset = useCallback((startYr, endYr) => {
    const newValues = [startYr || minYear, endYr || maxYear];
    setLocalValues(newValues);
    if (onChange) {
      onChange({
        temporal_start: newValues[0],
        temporal_end: newValues[1]
      });
    }
  }, [minYear, maxYear, onChange]);

  return (
    <div className={`temporal-slider ${className}`}>
      <div className="flex items-center justify-between mb-3">
        <label className="text-sm font-medium text-brand-fg">
          Temporal Range
        </label>
        <span className="text-xs text-muted">
          {localValues[0]} - {localValues[1]}
        </span>
      </div>

      <div className="px-2">
        <Slider
          range
          min={minYear}
          max={maxYear}
          value={localValues}
          onChange={disabled ? undefined : handleSliderChange}
          onAfterChange={disabled ? undefined : handleSliderAfterChange}
          disabled={disabled}
          trackStyle={[{ backgroundColor: disabled ? 'var(--brand-bg-elevated)' : 'var(--brand-accent-1)' }]}
          handleStyle={[
            {
              borderColor: disabled ? 'var(--brand-bg-elevated)' : 'var(--brand-accent-1)',
              backgroundColor: disabled ? 'var(--brand-bg-elevated)' : 'var(--brand-accent-1)'
            },
            {
              borderColor: disabled ? 'var(--brand-bg-elevated)' : 'var(--brand-accent-1)',
              backgroundColor: disabled ? 'var(--brand-bg-elevated)' : 'var(--brand-accent-1)'
            }
          ]}
          railStyle={{ backgroundColor: 'var(--brand-bg-elevated)' }}
          activeDotStyle={{ borderColor: disabled ? 'var(--brand-bg-elevated)' : 'var(--brand-accent-1)' }}
        />
      </div>

      <div className="flex justify-between text-xs text-muted mt-2">
        <span>{minYear}</span>
        <span>{maxYear}</span>
      </div>

      {/* Preset buttons */}
      <div className="flex gap-2 mt-3">
        <button
          onClick={() => handlePreset(2020, currentYear)}
          disabled={disabled}
          className="px-2 py-1 text-xs border border-slate-300 rounded hover:bg-slate-50 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          Recent (2020+)
        </button>
        <button
          onClick={() => handlePreset(minYear, 2010)}
          disabled={disabled}
          className="px-2 py-1 text-xs border border-slate-300 rounded hover:bg-slate-50 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          Historical (pre-2010)
        </button>
        <button
          onClick={handleClear}
          disabled={disabled}
          className="px-2 py-1 text-xs border border-slate-300 rounded hover:bg-slate-50 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          All Time
        </button>
        <button
          onClick={handleClear}
          disabled={disabled}
          className="px-2 py-1 text-xs text-slate-500 hover:text-slate-700 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          Clear
        </button>
      </div>
    </div>
  );
};

TemporalSlider.propTypes = {
  startYear: PropTypes.number,
  endYear: PropTypes.number,
  defaultStartYear: PropTypes.number,
  defaultEndYear: PropTypes.number,
  onChange: PropTypes.func,
  className: PropTypes.string,
  disabled: PropTypes.bool
};

export default TemporalSlider;