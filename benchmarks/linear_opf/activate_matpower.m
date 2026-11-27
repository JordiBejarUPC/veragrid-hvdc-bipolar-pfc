function success = activate_matpower()
% Activate the MATPOWER release stored inside this benchmark's virtual environment.
%
% :return: True when the local release has been activated for this MATLAB session.
% :rtype: logical
arguments (Output)
    success (1, 1) logical
end

% Resolve from this helper so activation does not depend on the working directory.
% benchmark_folder: char
benchmark_folder = fileparts(mfilename('fullpath'));
% matpower_folder: char
matpower_folder = fullfile(benchmark_folder, '.venv', 'share', 'matpower8.1');
success = false;

% The official installer registers the core solver and bundled dependencies.
% Keep those paths session-local rather than saving MATLAB's global path.
if isfile(fullfile(matpower_folder, 'install_matpower.m'))
    addpath(matpower_folder);
    if strcmp(which('runopf'), fullfile(matpower_folder, 'lib', 'runopf.m'))
        % The local release is already active; the installer rejects duplicates.
    else
        install_matpower(1, 0, 0);
    end
    % An already configured session needs no path changes and is still usable.
    success = strcmp(which('runopf'), fullfile(matpower_folder, 'lib', 'runopf.m'));
else
    fprintf(2, 'MATPOWER 8.1 is missing from %s.\n', matpower_folder);
end
end
