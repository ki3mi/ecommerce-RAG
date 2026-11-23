import knex from 'knex';
import type { ErrorRequestHandler } from 'express';
import type { z } from 'zod';

export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string) {
    super(message);
  }
}

export function validate<T extends z.ZodType>(schema: T, input: unknown): z.output<T> {
  const parsed = schema.safeParse(input);
  if (!parsed.success) {
    const issue = parsed.error.issues[0];
    const field = issue?.path.join('.');
    const message = field ? 'Revisa el campo «' + field + '».' : 'Revisa los datos enviados.';
    throw new ApiError(400, 'INVALID_INPUT', message);
  }
  return parsed.data;
}

export function sendError(
  response: Parameters<ErrorRequestHandler>[2],
  status: number,
  code: string,
  message: string,
) {
  response.status(status).json({ error: { code, message } });
}

export const handleError: ErrorRequestHandler = (error: unknown, _request, response, next) => {
  if (response.headersSent) {
    next(error);
    return;
  }
  if (error instanceof ApiError) {
    sendError(response, error.status, error.code, error.message);
    return;
  }

  const failure = error as { code?: string; type?: string };
  if (failure?.type === 'entity.parse.failed') {
    sendError(response, 400, 'INVALID_JSON', 'El cuerpo de la solicitud debe ser JSON válido.');
    return;
  }
  if (failure?.type === 'entity.too.large') {
    sendError(response, 413, 'PAYLOAD_TOO_LARGE', 'La solicitud supera el tamaño permitido.');
    return;
  }
  if (failure?.code === 'ER_DUP_ENTRY') {
    sendError(response, 409, 'DUPLICATE', 'Ya existe un registro con ese nombre, código o enlace.');
    return;
  }
  if (failure?.code === 'ER_ROW_IS_REFERENCED_2') {
    sendError(response, 409, 'CATEGORY_IN_USE', 'Mueve los productos asociados antes de eliminar la categoría.');
    return;
  }
  if (failure?.code === 'ER_NO_REFERENCED_ROW_2') {
    sendError(response, 409, 'CATEGORY_MISSING', 'La categoría seleccionada ya no está disponible.');
    return;
  }
  if (
    error instanceof knex.KnexTimeoutError ||
    ['ECONNREFUSED', 'ECONNRESET', 'ETIMEDOUT', 'PROTOCOL_CONNECTION_LOST'].includes(failure?.code ?? '')
  ) {
    sendError(response, 503, 'DATABASE_UNAVAILABLE', 'La tienda está temporalmente fuera de servicio. Inténtalo de nuevo.');
    return;
  }

  console.error('Error interno de la tienda', failure?.code ?? 'UNKNOWN');
  sendError(response, 500, 'INTERNAL_ERROR', 'Ocurrió un error. Inténtalo de nuevo.');
};
